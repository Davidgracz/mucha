package mucha.minecraft;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.phys.Vec3;
import net.neoforged.fml.ModList;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.event.server.ServerStoppingEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** Łączy ciało z mózgiem i pilnuje, żeby Mucha była na serwerze tylko jedna. */
final class MuchaServer {
    @Nullable private static BridgeClient bridge;
    private static boolean manual;

    private MuchaServer() {}

    static void onStarted(ServerStartedEvent event) {
        manual = false;
        String token = MuchaConfig.token();
        if (token.isEmpty()) {
            Mucha.LOG.warn("Brak tokena mostu ({}), Mucha będzie spać", MuchaConfig.TOKEN_ENV);
            return;
        }
        String version = ModList.get().getModFileById(Mucha.ID).versionString();
        bridge = new BridgeClient(MuchaConfig.port(), token, version);
        bridge.start();
    }

    static void onStopping(ServerStoppingEvent event) {
        if (bridge != null) bridge.stop();
        bridge = null;
    }

    static void onTick(ServerTickEvent.Post event) {
        if (bridge == null) return;
        FlyBody fly = null;
        for (JsonObject message = bridge.poll(); message != null; message = bridge.poll()) {
            if (manual) continue;
            if (fly == null) fly = body(event.getServer());
            if (fly != null) obey(fly, message);
        }
    }

    static boolean connected() {
        return bridge != null && bridge.connected();
    }

    /** Ręczne sterowanie komendami, do prób bez mózgu. Polecenia Muchy są wtedy pomijane. */
    static void setManual(boolean value) {
        manual = value;
    }

    static boolean manual() {
        return manual;
    }

    /** Wykonuje jedno polecenie mózgu. Nieznane i niepoprawne są pomijane. */
    static boolean obey(FlyBody fly, JsonObject message) {
        // Zasypiająca mucha dowie się o połączeniu dopiero w swoim ticku.
        fly.setAwake(true);
        switch (BridgeClient.typeOf(message)) {
            case "fly_to" -> {
                return fly.flyTo(new Vec3(number(message, "x"), number(message, "y"), number(message, "z")));
            }
            case "land" -> fly.land();
            case "stay" -> fly.stay();
            default -> {
                return false;
            }
        }
        return true;
    }

    private static double number(JsonObject message, String key) {
        JsonElement value = message.get(key);
        boolean valid = value != null && value.isJsonPrimitive() && value.getAsJsonPrimitive().isNumber();
        return valid ? value.getAsDouble() : Double.NaN;
    }

    // ---- jedno ciało -------------------------------------------------------

    /** Co tick od każdej muchy. Fałsz oznacza, że Muchą jest już ktoś inny. */
    static boolean supervise(FlyBody fly) {
        Registered data = data(((ServerLevel) fly.level()).getServer());
        if (data.id == null) data.set(fly.getUUID());
        if (!fly.getUUID().equals(data.id)) return false;
        fly.setAwake(manual || connected());
        return true;
    }

    /** Ciało Muchy, o ile jest teraz wczytane. */
    @Nullable static FlyBody body(MinecraftServer server) {
        UUID id = data(server).id;
        if (id == null) return null;
        for (ServerLevel level : server.getAllLevels()) {
            if (level.getEntity(id) instanceof FlyBody fly && fly.isAlive()) return fly;
        }
        return null;
    }

    /** Stawia Muchę w danym miejscu. Poprzednie ciało znika, także gdy wczyta się później. */
    static FlyBody summon(ServerLevel level, Vec3 where) {
        FlyBody old = body(level.getServer());
        if (old != null) old.discard();
        FlyBody fly = Mucha.FLY.get().create(level);
        fly.moveTo(where.x, where.y, where.z, 0.0F, 0.0F);
        data(level.getServer()).set(fly.getUUID());
        level.addFreshEntity(fly);
        return fly;
    }

    static Registered data(MinecraftServer server) {
        return server.overworld().getDataStorage()
            .computeIfAbsent(new SavedData.Factory<>(Registered::new, Registered::load), "mucha");
    }

    /** Która mucha na tym świecie jest Muchą. */
    static final class Registered extends SavedData {
        @Nullable private UUID id;

        static Registered load(CompoundTag tag, HolderLookup.Provider registries) {
            Registered data = new Registered();
            if (tag.hasUUID("id")) data.id = tag.getUUID("id");
            return data;
        }

        @Nullable UUID id() {
            return id;
        }

        void set(@Nullable UUID value) {
            id = value;
            setDirty();
        }

        @Override
        public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
            if (id != null) tag.putUUID("id", id);
            return tag;
        }
    }
}
