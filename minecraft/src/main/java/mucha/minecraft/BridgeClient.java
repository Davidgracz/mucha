package mucha.minecraft;

import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import com.google.gson.JsonParser;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.net.http.WebSocketHandshakeException;
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.Queue;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import javax.annotation.Nullable;

/**
 * Połączenie z mostem Muchy (mucha/minecraft_bridge.py), zawsze na 127.0.0.1.
 *
 * <p>Działa we własnych wątkach i sam ponawia połączenie. Serwer gry tylko sprawdza
 * {@link #connected()} i odbiera gotowe wiadomości, więc nigdy na nic nie czeka.
 */
final class BridgeClient {
    static final int PROTOCOL = 1;

    private static final int CLOSE_BAD_PROTOCOL = 4001;
    private static final int CLOSE_REPLACED = 4002;
    private static final int MAX_MESSAGE_CHARS = 64 * 1024;
    private static final int MAX_WAITING = 256;
    private static final int MAX_UNSENT = 32;
    private static final long FIRST_RETRY_SECONDS = 1;
    private static final long MAX_RETRY_SECONDS = 30;
    /** Po odmowie samo ponawianie nic nie da, trzeba poprawić ustawienia. */
    private static final long REFUSED_RETRY_SECONDS = 60;
    /** Most wysyła ping co 15 s. Dłuższa cisza oznacza, że Mucha się zawiesiła. */
    private static final long SILENCE_NANOS = TimeUnit.SECONDS.toNanos(40);

    private final URI uri;
    private final String token;
    private final String modVersion;
    private final HttpClient http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).build();
    private final ScheduledExecutorService timer = Executors.newSingleThreadScheduledExecutor(task -> {
        Thread thread = new Thread(task, "mucha-most");
        thread.setDaemon(true);
        return thread;
    });
    private final Queue<JsonObject> received = new ArrayBlockingQueue<>(MAX_WAITING);

    private volatile boolean connected;
    private volatile long lastTraffic;
    @Nullable private Session session;
    private long retrySeconds = FIRST_RETRY_SECONDS;
    private boolean stopped;
    private String lastProblem = "";

    BridgeClient(int port, String token, String modVersion) {
        this.uri = URI.create("ws://127.0.0.1:" + port + "/minecraft");
        this.token = token;
        this.modVersion = modVersion;
    }

    void start() {
        timer.execute(this::connect);
        timer.scheduleWithFixedDelay(this::checkSilence, 5, 5, TimeUnit.SECONDS);
    }

    synchronized void stop() {
        stopped = true;
        connected = false;
        timer.shutdownNow();
        if (session != null && session.socket != null) session.socket.abort();
        session = null;
        http.shutdownNow();
    }

    /** Prawda dopiero po przywitaniu, czyli gdy mózg naprawdę odpowiada. */
    boolean connected() {
        return connected;
    }

    /** Następna wiadomość od Muchy albo null. */
    @Nullable JsonObject poll() {
        return received.poll();
    }

    /** Wysyła w tle, w kolejności. Bez połączenia albo przy zatorze wiadomość przepada. */
    synchronized void send(JsonObject message) {
        Session current = session;
        if (!connected || current == null || current.socket == null || current.unsent >= MAX_UNSENT) return;
        String text = message.toString();
        WebSocket socket = current.socket;
        current.unsent++;
        // WebSocket przyjmuje następny tekst dopiero po wysłaniu poprzedniego.
        current.sending = current.sending
            .thenCompose(done -> socket.sendText(text, true))
            .handle((done, error) -> {
                sent(current);
                return null;
            });
    }

    private synchronized void sent(Session source) {
        source.unsent--;
    }

    private synchronized void connect() {
        if (stopped) return;
        Session next = new Session();
        session = next;
        http.newWebSocketBuilder()
            .header("Authorization", "Bearer " + token)
            .connectTimeout(Duration.ofSeconds(5))
            .buildAsync(uri, next)
            .whenComplete((socket, error) -> {
                if (error != null) failed(next, error);
            });
    }

    private void failed(Session source, Throwable error) {
        Throwable cause = error instanceof CompletionException && error.getCause() != null ? error.getCause() : error;
        if (cause instanceof WebSocketHandshakeException refused && refused.getResponse().statusCode() == 401) {
            lost(source, "Mucha odrzuciła token, sprawdź " + MuchaConfig.TOKEN_ENV, true);
        } else {
            lost(source, "Mucha nie odpowiada na " + uri, false);
        }
    }

    private synchronized void lost(Session source, String problem, boolean refused) {
        if (stopped || session != source) return;
        session = null;
        connected = false;
        received.clear();
        // Ten sam powód zapisujemy raz, a nie przy każdej próbie.
        if (!problem.equals(lastProblem)) Mucha.LOG.warn("{}. Mucha śpi, będę próbować dalej.", problem);
        lastProblem = problem;
        timer.schedule(this::connect, refused ? REFUSED_RETRY_SECONDS : retrySeconds, TimeUnit.SECONDS);
        retrySeconds = Math.min(MAX_RETRY_SECONDS, retrySeconds * 2);
    }

    private synchronized void welcomed(Session source) {
        if (stopped || session != source) return;
        connected = true;
        retrySeconds = FIRST_RETRY_SECONDS;
        lastProblem = "";
        Mucha.LOG.info("Połączono z Muchą");
    }

    private synchronized void checkSilence() {
        if (connected && System.nanoTime() - lastTraffic > SILENCE_NANOS) {
            Session silent = session;
            if (silent != null && silent.socket != null) silent.socket.abort();
            lost(silent, "Mucha przestała odpowiadać", false);
        }
    }

    private synchronized void accept(Session source, String text) {
        if (stopped || session != source) return;
        JsonObject message;
        try {
            message = JsonParser.parseString(text).getAsJsonObject();
        } catch (JsonParseException | IllegalStateException | StackOverflowError error) {
            Mucha.LOG.warn("Pominięto niepoprawną wiadomość od Muchy");
            return;
        }
        if (!connected) {
            if ("welcome".equals(typeOf(message))) welcomed(source);
        } else if (!received.offer(message)) {
            Mucha.LOG.warn("Za dużo wiadomości od Muchy naraz, pomijam nowe");
        }
    }

    static String typeOf(JsonObject message) {
        return message.get("type") != null && message.get("type").isJsonPrimitive() ? message.get("type").getAsString() : "";
    }

    /** Jedna próba połączenia. Spóźnione zdarzenia starej próby są ignorowane. */
    private final class Session implements WebSocket.Listener {
        private final StringBuilder partial = new StringBuilder();
        @Nullable private volatile WebSocket socket;
        private CompletableFuture<?> sending = CompletableFuture.completedFuture(null);
        private int unsent;

        @Override
        public void onOpen(WebSocket opened) {
            socket = opened;
            lastTraffic = System.nanoTime();
            JsonObject hello = new JsonObject();
            hello.addProperty("type", "hello");
            hello.addProperty("protocol", PROTOCOL);
            hello.addProperty("mod", modVersion);
            sending = opened.sendText(hello.toString(), true);
            opened.request(1);
        }

        @Override
        @Nullable public CompletionStage<?> onText(WebSocket from, CharSequence data, boolean last) {
            lastTraffic = System.nanoTime();
            if (partial.length() + data.length() > MAX_MESSAGE_CHARS) {
                from.abort();
                lost(this, "Mucha wysłała za dużą wiadomość", false);
                return null;
            }
            partial.append(data);
            if (last) {
                String text = partial.toString();
                partial.setLength(0);
                accept(this, text);
            }
            from.request(1);
            return null;
        }

        @Override
        @Nullable public CompletionStage<?> onPing(WebSocket from, ByteBuffer message) {
            lastTraffic = System.nanoTime();
            from.request(1);
            return null; // odpowiedź pong wysyła sam WebSocket
        }

        @Override
        @Nullable public CompletionStage<?> onClose(WebSocket from, int code, String reason) {
            switch (code) {
                case CLOSE_BAD_PROTOCOL -> lost(this, "Mod i Mucha mają różne wersje protokołu", true);
                case CLOSE_REPLACED -> lost(this, "Z Muchą połączył się inny serwer", true);
                default -> lost(this, "Mucha zakończyła połączenie", false);
            }
            return null;
        }

        @Override
        public void onError(WebSocket from, Throwable error) {
            lost(this, "Połączenie z Muchą się zerwało", false);
        }
    }
}
