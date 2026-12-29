package mucha.minecraft;

import com.google.gson.JsonObject;
import io.netty.buffer.ByteBuf;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.function.Consumer;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.neoforge.network.PacketDistributor;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;

/** Tylko komenda operatora może rozpocząć podgląd. Klient może go przedłużyć lub zamknąć. */
public final class FlyPanel {
    private static final Map<UUID, Integer> watchers = new HashMap<>();
    private static Consumer<Frame> receiver = frame -> {};

    private FlyPanel() {}

    public record Frame(boolean open, String data) implements CustomPacketPayload {
        static final Type<Frame> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath(Mucha.ID, "panel"));
        static final StreamCodec<ByteBuf, Frame> CODEC = StreamCodec.composite(
            ByteBufCodecs.BOOL, Frame::open, ByteBufCodecs.stringUtf8(4096), Frame::data, Frame::new);
        @Override public Type<Frame> type() { return TYPE; }
    }

    public record Watch(boolean keep) implements CustomPacketPayload {
        static final Type<Watch> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath(Mucha.ID, "watch"));
        static final StreamCodec<ByteBuf, Watch> CODEC =
            StreamCodec.composite(ByteBufCodecs.BOOL, Watch::keep, Watch::new);
        @Override public Type<Watch> type() { return TYPE; }
    }

    public static void setReceiver(Consumer<Frame> next) { receiver = next; }

    static void register(RegisterPayloadHandlersEvent event) {
        var registrar = event.registrar("1");
        registrar.playToClient(Frame.TYPE, Frame.CODEC, (packet, context) -> receiver.accept(packet));
        registrar.playToServer(Watch.TYPE, Watch.CODEC, (packet, context) -> {
            if (context.player() instanceof ServerPlayer player) {
                if (packet.keep() && player.hasPermissions(2)) watchers.replace(player.getUUID(), player.server.getTickCount());
                else watchers.remove(player.getUUID());
            }
        });
    }

    static void reset() { watchers.clear(); }

    static void open(ServerPlayer player) {
        if (!player.hasPermissions(2)) return;
        watchers.put(player.getUUID(), player.server.getTickCount());
        PacketDistributor.sendToPlayer(player, new Frame(true, report(player.server)));
    }

    static void tick(MinecraftServer server) {
        int now = server.getTickCount();
        if (watchers.isEmpty() || now % 4 != 0) return;
        Frame update = null;
        var entries = watchers.entrySet().iterator();
        while (entries.hasNext()) {
            var entry = entries.next();
            ServerPlayer player = server.getPlayerList().getPlayer(entry.getKey());
            if (player == null || !player.hasPermissions(2) || now - entry.getValue() > 100) {
                entries.remove();
                continue;
            }
            if (update == null) update = new Frame(false, report(server));
            PacketDistributor.sendToPlayer(player, update);
        }
    }

    private static String report(MinecraftServer server) {
        FlyBody fly = MuchaServer.body(server);
        boolean live = MuchaServer.connected() && !MuchaServer.manual();
        JsonObject out;
        if (fly == null) {
            out = new JsonObject();
            out.addProperty("action", MuchaServer.data(server).waiting() ? "Odradza się" : "Poza zasięgiem");
        } else {
            out = fly.report.sample(live, !fly.onGround(), fly.isFleeing(), fly.isAsleep());
            out.addProperty("hp", Math.round(fly.getHealth() * 10));
            out.addProperty("max", Math.round(fly.getMaxHealth() * 10));
        }
        out.addProperty("mode", MuchaServer.manual() ? "Ręcznie" : !live ? "Brak łącza"
            : out.has("appetite") ? "Neurony" : "Brak odczytu");
        return out.toString();
    }
}
