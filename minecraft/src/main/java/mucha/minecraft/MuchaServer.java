package mucha.minecraft;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.StringUtil;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.phys.Vec3;
import net.neoforged.fml.ModList;
import net.neoforged.neoforge.event.ServerChatEvent;
import net.neoforged.neoforge.event.entity.player.PlayerEvent;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.event.server.ServerStoppingEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** Łączy ciało z mózgiem i pilnuje, żeby Mucha była na serwerze tylko jedna. */
final class MuchaServer {
    /** Co tyle Mucha się rozgląda, a jej mózg podejmuje decyzję. */
    private static final long SENSES_NANOS = 3_000_000_000L;
    /** Uderzenie zgłaszane jest od razu, ale seria uderzeń nie zasypie mózgu. */
    private static final long HURT_NANOS = 500_000_000L;
    private static final int MAX_TEXT = 256;

    @Nullable private static BridgeClient bridge;
    private static long lastSenses;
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
        if (manual || !bridge.connected() || System.nanoTime() - lastSenses < SENSES_NANOS) return;
        if (fly == null) fly = body(event.getServer());
        // Bez graczy w tym świecie nie ma na co patrzeć i mózg nie traci na to czasu.
        if (fly != null && !fly.level().players().isEmpty()) look(fly);
    }

    private static void look(FlyBody fly) {
        lastSenses = System.nanoTime();
        bridge.send(Senses.of(fly));
    }

    static void onHurt(FlyBody fly) {
        if (manual || !connected() || !fly.isAlive() || System.nanoTime() - lastSenses < HURT_NANOS) return;
        if (body(((ServerLevel) fly.level()).getServer()) == fly) look(fly);
    }

    // ---- czat --------------------------------------------------------------

    /** Tylko publiczny czat: szeptów i komend to zdarzenie nie obejmuje. Bez ciała Mucha nie słyszy. */
    static void onChat(ServerChatEvent event) {
        if (manual || !connected() || body(event.getPlayer().server) == null) return;
        JsonObject message = new JsonObject();
        message.addProperty("type", "chat");
        message.addProperty("id", event.getPlayer().getUUID().toString());
        message.addProperty("name", event.getPlayer().getGameProfile().getName());
        message.addProperty("text", event.getRawText());
        bridge.send(message);
    }

    /** Przy pierwszym wejściu gracz dowiaduje się, że Mucha uczy się z czatu. */
    static void onLogin(PlayerEvent.PlayerLoggedInEvent event) {
        MinecraftServer server = event.getEntity().getServer();
        if (server != null && data(server).tell(event.getEntity().getUUID())) {
            event.getEntity().sendSystemMessage(Component.translatable("mucha.uczy_sie"));
        }
    }

    private static String clean(JsonObject message) {
        JsonElement value = message.get("text");
        if (value == null || !value.isJsonPrimitive() || !value.getAsJsonPrimitive().isString()) return "";
        String text = StringUtil.filterText(value.getAsString()).strip();
        return text.length() <= MAX_TEXT ? text : text.substring(0, MAX_TEXT);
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
            case "approach" -> {
                Player player = player(fly, message);
                return player != null && fly.flyTo(Senses.beside(player, fly));
            }
            // "bubble" to słowa z kanału głosowego: sam dymek, bez wpisu na czacie.
            case "say", "bubble" -> {
                String text = clean(message);
                if (text.isEmpty()) return false;
                fly.speak(text);
                if (BridgeClient.typeOf(message).equals("say")) {
                    ((ServerLevel) fly.level()).getServer().getPlayerList().broadcastSystemMessage(
                        Component.translatable("chat.type.text", fly.getType().getDescription(), text), false);
                }
            }
            case "land" -> fly.land();
            case "stay" -> fly.stay();
            default -> {
                return false;
            }
        }
        return true;
    }

    /** Gracz, którego Mucha nadal może zauważyć. */
    @Nullable private static Player player(FlyBody fly, JsonObject message) {
        JsonElement value = message.get("player");
        if (value == null || !value.isJsonPrimitive()) return null;
        for (Player player : fly.level().players()) {
            if (player.getUUID().toString().equals(value.getAsString()) && Senses.noticeable(player)) return player;
        }
        return null;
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
        /** Kto już wie, że Mucha uczy się z czatu. */
        private final Set<UUID> told = new HashSet<>();

        static Registered load(CompoundTag tag, HolderLookup.Provider registries) {
            Registered data = new Registered();
            if (tag.hasUUID("id")) data.id = tag.getUUID("id");
            for (Tag player : tag.getList("told", Tag.TAG_INT_ARRAY)) data.told.add(NbtUtils.loadUUID(player));
            return data;
        }

        @Nullable UUID id() {
            return id;
        }

        void set(@Nullable UUID value) {
            id = value;
            setDirty();
        }

        /** Prawda tylko za pierwszym razem. */
        boolean tell(UUID player) {
            if (!told.add(player)) return false;
            setDirty();
            return true;
        }

        @Override
        public CompoundTag save(CompoundTag tag, HolderLookup.Provider registries) {
            if (id != null) tag.putUUID("id", id);
            ListTag players = new ListTag();
            told.forEach(player -> players.add(NbtUtils.createUUID(player)));
            tag.put("told", players);
            return tag;
        }
    }
}
