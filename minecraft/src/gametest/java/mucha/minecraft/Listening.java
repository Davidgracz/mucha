package mucha.minecraft;

import com.google.gson.JsonObject;
import de.maxhenkel.voicechat.api.ForgeVoicechatPlugin;
import de.maxhenkel.voicechat.api.VoicechatPlugin;
import de.maxhenkel.voicechat.api.events.ClientReceiveSoundEvent;
import de.maxhenkel.voicechat.api.events.EventRegistration;
import java.util.UUID;
import net.minecraft.client.Minecraft;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.ClientTickEvent;

/**
 * Czy głos Muchy naprawdę dochodzi do gracza: gradlew runGlos. Prawdziwy klient z Simple Voice Chat
 * zakłada świat, Mucha odtwarza w nim cichy ton 440 Hz, a klient sprawdza, co usłyszał.
 */
@EventBusSubscriber(modid = Mucha.ID, value = Dist.CLIENT)
final class Listening {
    static final boolean ON = Boolean.getBoolean("mucha.glos");
    private static final int LIMIT_TICKS = 1200;

    private static boolean creating;
    private static int ticks;
    private static int played;
    private static volatile UUID fly;
    private static volatile int samples;
    private static volatile int crossings;
    private static volatile int loudest;

    private Listening() {}

    @SubscribeEvent
    static void tick(ClientTickEvent.Post event) {
        if (!ON) return;
        Minecraft game = Minecraft.getInstance();
        if (!creating) {
            if (game.screen == null || game.getOverlay() != null) return;
            creating = true;
            Photos.createWorld(game);
            return;
        }
        if (game.player == null || game.getSingleplayerServer() == null) return;
        ticks++;
        MinecraftServer server = game.getSingleplayerServer();
        if (ticks == 20) server.execute(() -> {
            ServerPlayer player = server.getPlayerList().getPlayers().getFirst();
            MuchaServer.setManual(true);
            fly = MuchaServer.summon(player.serverLevel(), player.position().add(3.0, 1.0, 0.0)).getUUID();
        });
        if (ticks > 20 && ticks % 10 == 0 && played == 0) server.execute(() -> {
            FlyBody body = MuchaServer.body(server);
            if (played > 0 || body == null || !Voice.heard(body)) return;
            played = ticks;
            for (JsonObject part : FlyTests.tone(2.0, 1)) {
                if (!MuchaServer.obey(body, part)) Mucha.LOG.error("GŁOS odrzucony kawałek");
            }
        });
        boolean late = played == 0 ? ticks > LIMIT_TICKS : ticks > played + 80;
        if (!late) return;
        double seconds = samples / (double) Voice.RATE;
        long pitch = Math.round(crossings / 2.0 / Math.max(seconds, 1e-9));
        boolean good = seconds > 1.8 && seconds < 2.3 && Math.abs(pitch - 440) < 20 && loudest > 500;
        Mucha.LOG.info("GŁOS {}: połączony {}, usłyszano {} s, ton {} Hz, głośność {}",
            good ? "OK" : "NIE DZIAŁA", played > 0, seconds, pitch, loudest);
        creating = true;
        played = Integer.MAX_VALUE / 2;
        game.stop();
    }

    /** Osobna wtyczka po stronie słuchacza. */
    @ForgeVoicechatPlugin
    public static final class Ear implements VoicechatPlugin {
        private short last;

        @Override
        public String getPluginId() {
            return "mucha_ucho";
        }

        @Override
        public void registerEvents(EventRegistration events) {
            if (!ON) return;
            events.registerEvent(ClientReceiveSoundEvent.EntitySound.class, event -> {
                if (!event.getEntityId().equals(fly)) return;
                for (short value : event.getRawAudio()) {
                    if ((value >= 0) != (last >= 0)) crossings++;
                    loudest = Math.max(loudest, Math.abs(value));
                    last = value;
                }
                samples += event.getRawAudio().length;
            });
        }
    }
}
