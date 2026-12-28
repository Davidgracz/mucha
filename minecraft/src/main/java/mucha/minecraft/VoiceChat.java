package mucha.minecraft;

import de.maxhenkel.voicechat.api.ForgeVoicechatPlugin;
import de.maxhenkel.voicechat.api.VoicechatConnection;
import de.maxhenkel.voicechat.api.VoicechatPlugin;
import de.maxhenkel.voicechat.api.VoicechatServerApi;
import de.maxhenkel.voicechat.api.audiochannel.AudioPlayer;
import de.maxhenkel.voicechat.api.audiochannel.EntityAudioChannel;
import de.maxhenkel.voicechat.api.events.EventRegistration;
import de.maxhenkel.voicechat.api.events.VoicechatServerStartedEvent;
import de.maxhenkel.voicechat.api.events.VoicechatServerStoppedEvent;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.world.entity.player.Player;

/**
 * Głos Muchy w Simple Voice Chat, słyszany z miejsca, w którym ona jest.
 *
 * <p>Klasę wczytuje dopiero Simple Voice Chat, po adnotacji. Reszta moda nie może jej używać,
 * bo bez niego gra by nie wystartowała.
 */
@ForgeVoicechatPlugin
public final class VoiceChat implements VoicechatPlugin {
    /** Tak daleko widać też dymek. */
    private static final float DISTANCE = 32.0F;

    @Override
    public String getPluginId() {
        return Mucha.ID;
    }

    @Override
    public void registerEvents(EventRegistration events) {
        events.registerEvent(VoicechatServerStartedEvent.class, event -> {
            VoicechatServerApi api = event.getVoicechat();
            // Własny suwak głośności u każdego gracza.
            api.registerVolumeCategory(api.volumeCategoryBuilder().setId(Mucha.ID).setName("Mucha").build());
            Voice.setSpeaker(new Speaker(api));
            Mucha.LOG.info("Mucha mówi przez Simple Voice Chat");
        });
        events.registerEvent(VoicechatServerStoppedEvent.class, event -> {
            Voice.stop();
            Voice.setSpeaker(null);
        });
    }

    private static final class Speaker implements Voice.Speaker {
        private final VoicechatServerApi api;
        @Nullable private AudioPlayer playing;

        Speaker(VoicechatServerApi api) {
            this.api = api;
        }

        @Override
        public boolean heard(FlyBody fly) {
            for (Player player : fly.level().players()) {
                if (player.distanceTo(fly) > DISTANCE) continue;
                VoicechatConnection connection = api.getConnectionOf(player.getUUID());
                if (connection != null && connection.isConnected() && !connection.isDisabled()) return true;
            }
            return false;
        }

        @Override
        public synchronized void play(FlyBody fly, short[] audio) {
            stop();
            EntityAudioChannel channel = api.createEntityAudioChannel(UUID.randomUUID(), api.fromEntity(fly));
            if (channel == null) return;
            channel.setCategory(Mucha.ID);
            channel.setDistance(DISTANCE);
            playing = api.createAudioPlayer(channel, api.createEncoder(), audio); // sam zamyka koder
            playing.startPlaying();
        }

        @Override
        public synchronized void stop() {
            if (playing != null) playing.stopPlaying();
            playing = null;
        }
    }
}
