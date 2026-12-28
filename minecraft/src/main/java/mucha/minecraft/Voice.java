package mucha.minecraft;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Base64;
import javax.annotation.Nullable;

/**
 * Składa nagranie głosu, które mózg przysyła w kawałkach (mucha/minecraft_voice.py).
 *
 * <p>Ta klasa nie zna Simple Voice Chat, więc bez niego mod działa dalej, tylko po cichu.
 * Odtwarzaniem zajmuje się {@link VoiceChat}, który zgłasza się tu sam.
 */
final class Voice {
    /** Mono, 16 bitów, 48 kHz: jedyny format Simple Voice Chat. */
    static final int RATE = 48_000;
    private static final int MAX_BYTES = 30 * RATE * Short.BYTES;

    interface Speaker {
        /** Czy ktoś z włączonym voice chatem jest w zasięgu. */
        boolean heard(FlyBody fly);

        /** Zaczyna mówić z ciała Muchy, przerywając poprzednie zdanie. */
        void play(FlyBody fly, short[] audio);

        void stop();
    }

    @Nullable private static volatile Speaker speaker;
    private static final ByteArrayOutputStream parts = new ByteArrayOutputStream();
    private static double id = Double.NaN;
    private static int next;

    private Voice() {}

    @Nullable static Speaker speaker() {
        return speaker;
    }

    static void setSpeaker(@Nullable Speaker value) {
        speaker = value;
    }

    static boolean heard(FlyBody fly) {
        Speaker current = speaker;
        return current != null && current.heard(fly);
    }

    static void stop() {
        Speaker current = speaker;
        if (current != null) current.stop();
    }

    /** Przyjmuje jeden kawałek. Po zgubionym albo zepsutym całe nagranie przepada. */
    static boolean receive(FlyBody fly, JsonObject message) {
        double from = MuchaServer.number(message, "id");
        double part = MuchaServer.number(message, "part");
        if (part == 0) {
            id = from;
            next = 0;
            parts.reset();
        }
        byte[] audio = decode(message.get("audio"));
        if (from != id || part != next || audio == null || parts.size() + audio.length > MAX_BYTES) {
            id = Double.NaN;
            parts.reset();
            return false;
        }
        next++;
        parts.writeBytes(audio);
        if (!MuchaServer.flag(message, "last")) return true;
        short[] sound = new short[parts.size() / Short.BYTES];
        ByteBuffer.wrap(parts.toByteArray()).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().get(sound);
        id = Double.NaN;
        parts.reset();
        Speaker current = speaker;
        if (current == null || sound.length == 0) return false;
        current.play(fly, sound);
        return true;
    }

    @Nullable private static byte[] decode(@Nullable JsonElement audio) {
        if (audio == null || !audio.isJsonPrimitive()) return null;
        try {
            return Base64.getDecoder().decode(audio.getAsString());
        } catch (IllegalArgumentException error) {
            return null;
        }
    }
}
