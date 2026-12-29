package mucha.minecraft;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.particles.ParticleOptions;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.util.StringUtil;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemUtils;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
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
    private static final int RESPAWN_TICKS = 200;
    /** Tak blisko musi być gracz, żeby Mucha mogła zjeść mu z ręki. */
    private static final double EAT_DISTANCE = 6.0;

    @Nullable private static BridgeClient bridge;
    private static long lastSenses;
    private static int respawnTicks;
    /** Do kiedy mózg chce obrazu z oczu; prośbę ponawia co kilka sekund. */
    private static long lookUntil;
    private static final int VISION_TICKS = 4;
    private static boolean manual;

    private MuchaServer() {}

    static void onStarted(ServerStartedEvent event) {
        manual = false;
        respawnTicks = RESPAWN_TICKS;
        lookUntil = System.nanoTime();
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
        FlyPanel.reset();
        if (bridge != null) bridge.stop();
        bridge = null;
    }

    static void onTick(ServerTickEvent.Post event) {
        respawn(event.getServer());
        FlyPanel.tick(event.getServer());
        if (bridge == null) return;
        FlyBody fly = null;
        for (JsonObject message = bridge.poll(); message != null; message = bridge.poll()) {
            if (tell(event.getServer(), message) || manual) continue;
            if (fly == null) fly = body(event.getServer());
            if (fly != null) obey(fly, message);
        }
        if (manual || !bridge.connected()) return;
        boolean see = lookUntil - System.nanoTime() > 0 && event.getServer().getTickCount() % VISION_TICKS == 0;
        boolean sense = System.nanoTime() - lastSenses >= SENSES_NANOS;
        if (!see && !sense) return;
        if (fly == null) fly = body(event.getServer());
        if (see && fly != null && !fly.level().players().isEmpty()) {
            JsonObject vision = Senses.vision(fly, VISION_TICKS);
            fly.report.observe(vision);
            bridge.send(vision);
        }
        if (!sense) return;
        // Bez graczy w tym świecie nie ma na co patrzeć i mózg nie traci na to czasu.
        if (fly != null && !fly.level().players().isEmpty()) look(fly);
    }

    private static void look(FlyBody fly) {
        lastSenses = System.nanoTime();
        bridge.send(Senses.of(fly));
    }

    static void onHurt(FlyBody fly) {
        fly.report.hit();
        if (manual || !connected() || !fly.isAlive() || System.nanoTime() - lastSenses < HURT_NANOS) return;
        if (body(((ServerLevel) fly.level()).getServer()) == fly) look(fly);
    }

    // ---- dotyk i śmierć ----------------------------------------------------

    /** Zgłasza mózgowi, co ktoś zrobił Musze. Bez gracza: krzywda bez winnego. */
    static void onTouch(FlyBody fly, String kind, @Nullable Player player) {
        if (manual || !connected()) return;
        // Zabitej nie ma już wśród żywych, więc porównujemy numer, a nie ciało.
        if (!fly.getUUID().equals(data(((ServerLevel) fly.level()).getServer()).id)) return;
        JsonObject message = player == null ? new JsonObject() : person(player);
        message.addProperty("type", "touch");
        message.addProperty("kind", kind.equals("offer_bitter") ? "offer" : kind);
        if (kind.equals("offer_bitter")) message.addProperty("taste", "bitter");
        bridge.send(message);
    }

    private static JsonObject person(Player player) {
        JsonObject message = new JsonObject();
        message.addProperty("id", player.getUUID().toString());
        message.addProperty("name", player.getGameProfile().getName());
        return message;
    }

    /** Prośba o kod do połączenia konta z Discordem. Fałsz, gdy mózg nie odpowiada. */
    static boolean askForCode(ServerPlayer player) {
        if (!connected()) return false;
        JsonObject message = person(player);
        message.addProperty("type", "link");
        bridge.send(message);
        return true;
    }

    static void onDeath(FlyBody fly) {
        ServerLevel level = (ServerLevel) fly.level();
        Registered data = data(level.getServer());
        if (!fly.getUUID().equals(data.id)) return;
        Voice.stop();
        // Bez pewnego miejsca (np. zginęła, zanim usiadła) wraca na początek świata.
        Vec3 where = fly.lastPerch();
        if (where == null) {
            level = level.getServer().overworld();
            where = Vec3.atBottomCenterOf(level.getSharedSpawnPos());
        }
        data.bury(level.dimension(), where.add(0.0, 1.0, 0.0));
        respawnTicks = RESPAWN_TICKS;
    }

    /** Śmierć nic nie kasuje w mózgu: po chwili wraca ta sama Mucha w nowym ciele. */
    private static void respawn(MinecraftServer server) {
        Registered data = data(server);
        if (data.grave == null || --respawnTicks > 0) return;
        ServerLevel level = server.getLevel(data.graveLevel);
        Vec3 where = data.grave;
        if (level == null) level = server.overworld();
        level.getChunkAt(BlockPos.containing(where)); // bez wczytania ciało nie trafiłoby do świata
        summon(level, where);
    }

    // ---- czat --------------------------------------------------------------

    /** Tylko publiczny czat: szeptów i komend to zdarzenie nie obejmuje. Bez ciała Mucha nie słyszy. */
    static void onChat(ServerChatEvent event) {
        if (manual || !connected() || body(event.getPlayer().server) == null) return;
        JsonObject message = person(event.getPlayer());
        message.addProperty("type", "chat");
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
            // "bubble" to sam dymek, bez wpisu na czacie.
            case "say", "bubble" -> {
                String text = clean(message);
                if (text.isEmpty()) return false;
                fly.speak(text);
                if (BridgeClient.typeOf(message).equals("say")) {
                    ((ServerLevel) fly.level()).getServer().getPlayerList().broadcastSystemMessage(
                        Component.translatable("chat.type.text", fly.getType().getDescription(), text), false);
                }
            }
            case "voice" -> {
                return Voice.receive(fly, message);
            }
            case "eat" -> {
                return eat(fly, player(fly, message));
            }
            case "emote" -> {
                return emote(fly, text(message, "mood"));
            }
            case "look" -> lookUntil = System.nanoTime() + (long) (Math.clamp(number(message, "seconds"), 0.0, 60.0) * 1e9);
            case "steer" -> {
                fly.report.brain(message);
                fly.steer(new FlyBody.Steering(
                    unit(message, "turn"), unit(message, "speed"), unit(message, "lift"), unit(message, "escape"),
                    flag(message, "land"), flag(message, "takeoff")));
            }
            case "land" -> fly.land();
            case "stay" -> fly.stay();
            default -> {
                return false;
            }
        }
        return true;
    }

    /** Liczba w -1..1; wszystko inne to zero. */
    private static float unit(JsonObject message, String key) {
        double value = number(message, key);
        return Double.isFinite(value) ? (float) Math.clamp(value, -1.0, 1.0) : 0.0F;
    }

    static boolean flag(JsonObject message, String key) {
        return text(message, key).equals("true");
    }

    /** Zjada jedną sztukę z ręki, o ile gracz nadal ją podaje. */
    private static boolean eat(FlyBody fly, @Nullable Player player) {
        if (player == null || player.distanceTo(fly) > EAT_DISTANCE) return false;
        for (InteractionHand hand : InteractionHand.values()) {
            ItemStack item = player.getItemInHand(hand);
            if (!Senses.sweet(item) && !Senses.bitter(item)) continue;
            boolean honey = item.is(Items.HONEY_BOTTLE);
            if (honey) player.setItemInHand(hand, ItemUtils.createFilledResult(item, player, Items.GLASS_BOTTLE.getDefaultInstance()));
            else item.consume(1, player);
            fly.report.meal();
            fly.heal(2.0F);
            fly.playSound(SoundEvents.GENERIC_EAT, 0.4F, 1.8F);
            onTouch(fly, "fed", player);
            return true;
        }
        return false;
    }

    /** Pokazuje graczom, jak Mucha przyjęła to, co się stało. */
    private static boolean emote(FlyBody fly, String kind) {
        ParticleOptions particle = switch (kind) {
            case "happy" -> ParticleTypes.HEART;
            case "angry" -> ParticleTypes.ANGRY_VILLAGER;
            case "refuse" -> ParticleTypes.SMOKE;
            default -> null;
        };
        if (particle == null) return false;
        ((ServerLevel) fly.level()).sendParticles(particle, fly.getX(), fly.getY() + 0.5, fly.getZ(), 4, 0.2, 0.1, 0.2, 0.0);
        return true;
    }

    /** Wiadomość o łączeniu kont, widoczna tylko dla tego gracza. Działa też, gdy Muchy nie ma w pobliżu. */
    static boolean tell(MinecraftServer server, JsonObject message) {
        String type = BridgeClient.typeOf(message);
        if (!type.equals("link_code") && !type.equals("linked")) return false;
        ServerPlayer player;
        try {
            player = server.getPlayerList().getPlayer(UUID.fromString(text(message, "player")));
        } catch (IllegalArgumentException error) {
            return false;
        }
        if (player == null) return false;
        boolean done = type.equals("linked");
        String value = StringUtil.filterText(text(message, done ? "name" : "code"));
        player.sendSystemMessage(Component.translatable(done ? "mucha.polaczono" : "mucha.kod",
            Component.literal(value).withStyle(ChatFormatting.YELLOW)));
        return true;
    }

    private static String text(JsonObject message, String key) {
        JsonElement value = message.get(key);
        return value != null && value.isJsonPrimitive() ? value.getAsString() : "";
    }

    /** Gracz, którego Mucha nadal może zauważyć. */
    @Nullable private static Player player(FlyBody fly, JsonObject message) {
        String id = text(message, "player");
        for (Player player : fly.level().players()) {
            if (player.getUUID().toString().equals(id) && Senses.noticeable(player)) return player;
        }
        return null;
    }

    static double number(JsonObject message, String key) {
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
        /** Zabita Mucha czeka na nowe ciało; po restarcie serwera też. */
        @Nullable private Vec3 grave;
        private ResourceKey<Level> graveLevel = Level.OVERWORLD;

        static Registered load(CompoundTag tag, HolderLookup.Provider registries) {
            Registered data = new Registered();
            if (tag.hasUUID("id")) data.id = tag.getUUID("id");
            for (Tag player : tag.getList("told", Tag.TAG_INT_ARRAY)) data.told.add(NbtUtils.loadUUID(player));
            if (tag.contains("grave", Tag.TAG_COMPOUND)) {
                CompoundTag grave = tag.getCompound("grave");
                data.grave = new Vec3(grave.getDouble("x"), grave.getDouble("y"), grave.getDouble("z"));
                ResourceLocation level = ResourceLocation.tryParse(grave.getString("level"));
                if (level != null) data.graveLevel = ResourceKey.create(Registries.DIMENSION, level);
            }
            return data;
        }

        @Nullable UUID id() {
            return id;
        }

        /** Nowe ciało, więc nie ma już na co czekać. */
        void set(@Nullable UUID value) {
            id = value;
            grave = null;
            setDirty();
        }

        void bury(ResourceKey<Level> level, Vec3 where) {
            graveLevel = level;
            grave = where;
            setDirty();
        }

        boolean waiting() {
            return grave != null;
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
            if (grave != null) {
                CompoundTag where = new CompoundTag();
                where.putString("level", graveLevel.location().toString());
                where.putDouble("x", grave.x);
                where.putDouble("y", grave.y);
                where.putDouble("z", grave.z);
                tag.put("grave", where);
            }
            return tag;
        }
    }
}
