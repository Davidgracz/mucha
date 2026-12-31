package mucha.minecraft;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.locks.LockSupport;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestAssertException;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.BeehiveBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.CakeBlock;
import net.minecraft.world.level.block.SweetBerryBushBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.ServerChatEvent;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

/** Testy ciała na serwerze gry: gradlew runGameTestServer. Szablon to pokój 11x9x11 z kamienną podłogą. */
@GameTestHolder(Mucha.ID)
@PrefixGameTestTemplate(false)
public final class FlyTests {
    private static final String ROOM = "pusty";
    /** Testy z jednym, wspólnym dla serwera ciałem Muchy idą po kolei, osobno od reszty. */
    private static final String ALONE = "mucha_sama";

    private static final int VOICE_PART = 16_000;

    private FlyTests() {}

    @GameTest(template = ROOM)
    public static void panel_muchy(GameTestHelper helper) {
        PanelTest.verify();
        helper.succeed();
    }

    /** Gra stawia szablon o blok wyżej niż początek testu. Tutaj y = 0 to podłoga pokoju. */
    private static final int FLOOR = 1;

    private static Vec3 at(GameTestHelper helper, double x, double y, double z) {
        helper.assertBlockPresent(Blocks.STONE, 0, FLOOR, 0);
        helper.assertBlockPresent(Blocks.AIR, 0, FLOOR + 1, 0);
        return helper.absoluteVec(new Vec3(x, y + FLOOR, z));
    }

    private static FlyBody fly(GameTestHelper helper, double x, double y, double z, boolean awake) {
        FlyBody fly = Mucha.FLY.get().create(helper.getLevel());
        fly.release();
        Vec3 where = at(helper, x, y, z);
        fly.moveTo(where.x, where.y, where.z, 0.0F, 0.0F);
        fly.setAwake(awake);
        helper.getLevel().addFreshEntity(fly);
        return fly;
    }

    private static void fill(GameTestHelper helper, int x1, int y1, int z1, int x2, int y2, int z2, Block block) {
        BlockPos.betweenClosed(x1, y1 + FLOOR, z1, x2, y2 + FLOOR, z2).forEach(pos -> helper.setBlock(pos.immutable(), block));
    }

    @GameTest(template = ROOM, timeoutTicks = 400)
    public static void leci_nad_sciana_do_celu(GameTestHelper helper) {
        fill(helper, 5, 1, 0, 5, 4, 10, Blocks.STONE);
        FlyBody fly = fly(helper, 2.5, 2.5, 5.5, true);
        Vec3 target = at(helper, 8.5, 2.5, 5.5);
        helper.assertTrue(fly.flyTo(target), "polecenie odrzucone");
        helper.succeedWhen(() -> {
            helper.assertTrue(fly.position().distanceTo(target) < 1.5, "nie doleciała");
            helper.assertTrue(fly.order() == FlyBody.Order.STAY, "nadal leci");
            helper.assertFalse(fly.onGround(), "ma wisieć w powietrzu");
        });
    }

    @GameTest(template = ROOM, timeoutTicks = 400)
    public static void siada_i_nie_zasypia_gdy_mozg_dziala(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 6.0, 5.5, true);
        fly.land();
        helper.startSequence()
            .thenWaitUntil(() -> helper.assertTrue(fly.onGround(), "nie usiadła"))
            .thenExecuteFor(60, () -> {
                helper.assertTrue(fly.onGround(), "zerwała się");
                helper.assertFalse(fly.isAsleep(), "zasnęła mimo połączenia");
                helper.assertTrue(fly.getHealth() == fly.getMaxHealth(), "zraniła się przy lądowaniu");
            })
            .thenSucceed();
    }

    @GameTest(template = ROOM, timeoutTicks = 600)
    public static void bez_mozgu_siada_i_zasypia_potem_sie_budzi(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 5.0, 5.5, true);
        fly.flyTo(at(helper, 9.0, 6.0, 9.0));
        helper.startSequence()
            .thenIdle(10)
            .thenExecute(() -> fly.setAwake(false))
            .thenWaitUntil(() -> helper.assertTrue(fly.isAsleep() && fly.onGround(), "nie śpi na ziemi"))
            .thenExecuteFor(40, () -> helper.assertTrue(fly.isAsleep() && fly.onGround(), "obudziła się sama"))
            .thenExecute(() -> fly.setAwake(true))
            .thenIdle(2)
            .thenExecute(() -> {
                helper.assertFalse(fly.isAsleep(), "nie obudziła się");
                helper.assertTrue(fly.order() == FlyBody.Order.STAY, "wróciła do starego polecenia");
            })
            .thenSucceed();
    }

    /** Ciało niczego nie wybiera: bez polecenia nie rusza się ani w powietrzu, ani na ziemi. */
    @GameTest(template = ROOM, timeoutTicks = 500)
    public static void bez_polecenia_zostaje_w_miejscu(GameTestHelper helper) {
        FlyBody hovering = fly(helper, 2.5, 4.0, 2.5, true);
        FlyBody sitting = fly(helper, 8.5, 1.0, 8.5, true);
        sitting.land();
        Vec3 inAir = hovering.position();
        Vec3[] onFloor = new Vec3[1];
        helper.startSequence()
            .thenWaitUntil(() -> helper.assertTrue(sitting.onGround(), "nie usiadła"))
            .thenIdle(10)
            .thenExecute(() -> {
                sitting.stay();
                onFloor[0] = sitting.position();
            })
            .thenExecuteFor(200, () -> {
                helper.assertTrue(hovering.position().distanceTo(inAir) < 0.05, "odleciała bez polecenia");
                helper.assertTrue(sitting.position().distanceTo(onFloor[0]) < 0.05, "ruszyła się bez polecenia: " + sitting.position().subtract(onFloor[0]));
            })
            .thenSucceed();
    }

    @GameTest(template = ROOM, timeoutTicks = 600)
    public static void nie_siada_na_wodzie_ani_magmie(GameTestHelper helper) {
        fill(helper, 1, 0, 1, 9, 0, 9, Blocks.WATER);
        fill(helper, 4, 0, 4, 6, 0, 6, Blocks.MAGMA_BLOCK);
        FlyBody fly = fly(helper, 5.5, 4.0, 5.5, false);
        helper.succeedWhen(() -> {
            helper.assertTrue(fly.isAsleep() && fly.onGround(), "nie śpi na lądzie: " + helper.relativeVec(fly.position()) + " " + fly.onGround() + " " + fly.isAsleep());
            helper.assertTrue(helper.getLevel().getBlockState(fly.getOnPos()).is(Blocks.STONE), "siedzi nie na kamieniu");
            helper.assertTrue(helper.getLevel().getBlockState(BlockPos.containing(at(helper, 2.5, 0.0, 2.5))).is(Blocks.WATER), "zniknęła woda");
            helper.assertTrue(fly.getHealth() == fly.getMaxHealth(), "zraniła się");
        });
    }

    @GameTest(template = ROOM, timeoutTicks = 600)
    public static void odpuszcza_cel_nie_do_osiagniecia(GameTestHelper helper) {
        fill(helper, 7, 1, 4, 9, 4, 6, Blocks.STONE);
        fill(helper, 8, 2, 5, 8, 2, 5, Blocks.AIR);
        FlyBody fly = fly(helper, 2.5, 2.5, 5.5, true);
        fly.flyTo(at(helper, 8.5, 2.2, 5.5));
        helper.succeedWhen(() -> helper.assertTrue(fly.order() == FlyBody.Order.STAY, "próbuje bez końca"));
    }

    @GameTest(template = ROOM)
    public static void pomija_niepoprawne_polecenia(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 4.0, 5.5, true);
        for (String bad : new String[] {
            "{}", "{\"type\":5}", "{\"type\":{}}", "{\"type\":\"nieznane\"}", "{\"type\":\"fly_to\"}",
            "{\"type\":\"fly_to\",\"x\":\"1\",\"y\":2,\"z\":3}", "{\"type\":\"fly_to\",\"x\":1e999,\"y\":2,\"z\":3}",
            "{\"type\":\"fly_to\",\"x\":30000000,\"y\":64,\"z\":30000000}",
        }) {
            helper.assertFalse(MuchaServer.obey(fly, JsonParser.parseString(bad).getAsJsonObject()), "przyjęto " + bad);
            helper.assertTrue(fly.order() == FlyBody.Order.STAY, "ruszyła po " + bad);
        }
        Vec3 near = fly.position().add(2.0, 0.0, 0.0);
        JsonObject good = new JsonObject();
        good.addProperty("type", "fly_to");
        good.addProperty("x", near.x);
        good.addProperty("y", near.y);
        good.addProperty("z", near.z);
        helper.assertTrue(MuchaServer.obey(fly, good) && fly.order() == FlyBody.Order.FLY, "odrzucono dobre polecenie");
        helper.succeed();
    }

    @GameTest(template = ROOM, batch = ALONE + "_1", timeoutTicks = 200)
    public static void mucha_jest_tylko_jedna(GameTestHelper helper) {
        Vec3 where = at(helper, 3.5, 3.0, 3.5);
        FlyBody first = MuchaServer.summon(helper.getLevel(), where);
        FlyBody second = MuchaServer.summon(helper.getLevel(), where.add(3.0, 0.0, 0.0));
        FlyBody stray = Mucha.FLY.get().create(helper.getLevel()); // np. z /summon albo stare ciało z niewczytanego miejsca
        stray.moveTo(where.x, where.y, where.z + 3.0);
        helper.getLevel().addFreshEntity(stray);
        helper.startSequence()
            .thenIdle(5)
            .thenExecute(() -> {
                helper.assertTrue(first.isRemoved() && stray.isRemoved(), "zostało drugie ciało");
                helper.assertTrue(MuchaServer.body(helper.getLevel().getServer()) == second, "zniknęła właściwa");
                // Zapis świata: po restarcie serwera to nadal ta sama mucha.
                var registries = helper.getLevel().registryAccess();
                CompoundTag saved = MuchaServer.data(helper.getLevel().getServer()).save(new CompoundTag(), registries);
                helper.assertTrue(second.getUUID().equals(MuchaServer.Registered.load(saved, registries).id()), "zapomniana");
                forget(helper, second);
            })
            .thenSucceed();
    }

    @GameTest(template = ROOM, batch = ALONE + "_3", timeoutTicks = 600)
    public static void komendy_do_prob_bez_mozgu(GameTestHelper helper) {
        MinecraftServer server = helper.getLevel().getServer();
        CommandSourceStack admin = server.createCommandSourceStack().withLevel(helper.getLevel())
            .withPosition(at(helper, 5.5, 1.0, 5.5)).withPermission(2);
        command(admin, "przywolaj");
        FlyBody fly = MuchaServer.body(server);
        helper.assertTrue(fly != null, "nie przywołano");
        command(admin, "lec ~2 ~2 ~2");
        helper.assertTrue(fly.order() != FlyBody.Order.FLY, "komenda ominęła mózg bez trybu ręcznego");
        command(admin.withPermission(0), "recznie tak");
        helper.assertFalse(MuchaServer.manual(), "zwykły gracz przejął Muchę");
        var commands = server.getCommands().getDispatcher().getRoot().getChild("mucha");
        for (var child : commands.getChildren()) {
            boolean open = commands.canUse(admin.withPermission(0)) && child.canUse(admin.withPermission(0));
            helper.assertTrue(open == child.getName().equals("polacz"), "złe uprawnienia: " + child.getName());
        }
        command(admin, "recznie tak");
        command(admin, "lec ~2 ~2 ~2");
        helper.assertTrue(fly.order() == FlyBody.Order.FLY, "nie leci");
        Vec3 target = at(helper, 7.5, 3.0, 7.5);
        helper.startSequence()
            .thenWaitUntil(() -> helper.assertTrue(fly.position().distanceTo(target) < 1.5, "nie doleciała"))
            .thenExecute(() -> command(admin, "siadz"))
            .thenWaitUntil(() -> helper.assertTrue(fly.onGround() && !fly.isAsleep(), "nie usiadła"))
            .thenExecute(() -> command(admin, "recznie nie"))
            .thenWaitUntil(() -> helper.assertTrue(fly.isAsleep() != MuchaServer.connected(), "nie oddano sterowania"))
            .thenExecute(() -> forget(helper, fly))
            .thenSucceed();
    }

    private static void command(CommandSourceStack source, String text) {
        source.getServer().getCommands().performPrefixedCommand(source.withSuppressedOutput(), "mucha " + text);
    }

    // ---- zmysły i polecenia ------------------------------------------------

    /** Udawany gracz widzi go cały serwer, więc testy z nim idą osobno i po sobie sprzątają. */
    private static ServerPlayer player(GameTestHelper helper, double x, double y, double z) {
        ServerPlayer player = helper.makeMockServerPlayerInLevel();
        Vec3 where = at(helper, x, y, z);
        player.moveTo(where.x, where.y, where.z, 0.0F, 0.0F);
        return player;
    }

    private static void leave(ServerPlayer player) {
        player.server.getPlayerList().remove(player);
    }

    private static JsonObject order(String type, String key, String value) {
        JsonObject order = new JsonObject();
        order.addProperty("type", type);
        order.addProperty(key, value);
        return order;
    }

    @GameTest(template = ROOM, batch = ALONE + "_4")
    public static void zmysly_opisuja_otoczenie(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 2.5, 5.5, true);
        JsonObject empty = Senses.of(fly);
        helper.assertTrue(empty.getAsJsonArray("players").isEmpty() && empty.getAsJsonArray("places").isEmpty(), "bez graczy nie ma dokąd lecieć");

        ServerPlayer player = player(helper, 5.5, 1.0, 8.5);
        JsonObject calm = Senses.of(fly);
        JsonObject seen = calm.getAsJsonArray("players").get(0).getAsJsonObject();
        helper.assertTrue(seen.get("id").getAsString().equals(player.getUUID().toString()), "nie ten gracz");
        helper.assertTrue(Math.abs(seen.get("distance").getAsDouble() - player.distanceTo(fly)) < 0.01, "zła odległość");
        helper.assertFalse(seen.get("food").getAsBoolean(), "czuje jedzenie, którego nie ma");
        helper.assertTrue(calm.getAsJsonArray("threats").isEmpty() && !calm.get("hurt").getAsBoolean(), "boi się bez powodu");
        helper.assertTrue(calm.getAsJsonArray("places").size() >= 4, "za mało miejsc: " + calm.get("places"));

        player.setItemInHand(InteractionHand.MAIN_HAND, Items.APPLE.getDefaultInstance());
        Mob zombie = EntityType.ZOMBIE.create(helper.getLevel());
        zombie.setNoAi(true);
        zombie.moveTo(at(helper, 2.5, 1.0, 5.5));
        helper.getLevel().addFreshEntity(zombie);
        helper.setBlock(new BlockPos(8, 1 + FLOOR, 5), Blocks.FIRE);
        fly.hurt(fly.damageSources().mobAttack(zombie), 1.0F);
        JsonObject bad = Senses.of(fly);
        helper.assertTrue(bad.getAsJsonArray("players").get(0).getAsJsonObject().get("food").getAsBoolean(), "nie czuje jabłka");
        helper.assertTrue(bad.get("hurt").getAsBoolean(), "nie czuje uderzenia");
        String threats = bad.get("threats").toString();
        for (String kind : new String[] {"monster", "fire", "attacker"}) helper.assertTrue(threats.contains(kind), "brak " + kind + ": " + threats);
        helper.assertFalse(Senses.of(fly).get("hurt").getAsBoolean(), "jedno uderzenie zgłoszone dwa razy");

        player.setInvisible(true);
        helper.assertTrue(Senses.of(fly).getAsJsonArray("players").isEmpty(), "widzi niewidzialnego");
        zombie.discard();
        leave(player);
        helper.succeed();
    }

    /** Każde oferowane miejsce jest wolne i osiągalne, a za ścianę żadne nie prowadzi. */
    @GameTest(template = ROOM, batch = ALONE + "_5", timeoutTicks = 1200)
    public static void miejsca_sa_osiagalne(GameTestHelper helper) {
        ServerPlayer player = player(helper, 5.5, 1.0, 5.5);
        FlyBody fly = fly(helper, 5.5, 3.5, 5.5, true);
        AABB room = new AABB(at(helper, 1.0, 1.0, 1.0), at(helper, 10.0, 8.0, 10.0));
        for (int[] wall : new int[][] {{0, 0, 10, 0}, {0, 10, 10, 10}, {0, 0, 0, 10}, {10, 0, 10, 10}}) {
            fill(helper, wall[0], 1, wall[1], wall[2], 7, wall[3], Blocks.STONE);
        }
        fill(helper, 0, 8, 0, 10, 8, 10, Blocks.STONE);
        var places = Senses.of(fly).getAsJsonArray("places");
        helper.assertTrue(places.size() == 8, "miejsc: " + places.size());
        int[] next = {0};
        for (var row : places) {
            Vec3 where = point(row.getAsJsonObject());
            helper.assertTrue(room.contains(where), "za ścianą: " + helper.relativeVec(where));
        }
        helper.startSequence().thenWaitUntil(() -> {
            if (fly.order() == FlyBody.Order.STAY) {
                if (next[0] > 0) {
                    Vec3 goal = point(places.get(next[0] - 1).getAsJsonObject());
                    if (fly.position().distanceTo(goal) > 1.5) next[0] = 100; // odpuściła
                }
                if (next[0] < 8) fly.flyTo(point(places.get(next[0]++).getAsJsonObject()));
                else next[0]++;
            }
            helper.assertTrue(next[0] > 8, "miejsce " + next[0]);
        }).thenExecute(() -> {
            leave(player);
            helper.assertTrue(next[0] < 100, "nie doleciała do oferowanego miejsca");
        }).thenSucceed();
    }

    private static Vec3 point(JsonObject row) {
        return new Vec3(row.get("x").getAsDouble(), row.get("y").getAsDouble(), row.get("z").getAsDouble());
    }

    @GameTest(template = ROOM, batch = ALONE + "_6", timeoutTicks = 600)
    public static void podlatuje_do_gracza_i_mowi(GameTestHelper helper) {
        FlyBody fly = fly(helper, 1.5, 3.0, 1.5, true);
        helper.assertFalse(MuchaServer.obey(fly, order("approach", "player", new UUID(1, 2).toString())), "leci do nikogo");
        ServerPlayer player = player(helper, 8.5, 1.0, 8.5);
        helper.assertTrue(MuchaServer.obey(fly, order("approach", "player", player.getUUID().toString())), "nie chce lecieć");
        helper.assertFalse(MuchaServer.obey(fly, order("say", "text", " \n ")), "powiedziała nic");
        helper.assertTrue(MuchaServer.obey(fly, order("bubble", "text", "no \u00a7csiema\n" + "a".repeat(400))), "nie mówi");
        helper.assertTrue(fly.speech().startsWith("no csiema") && fly.speech().length() == 256, "zły dymek: " + fly.speech());
        helper.assertTrue(MuchaServer.obey(fly, order("say", "text", "siema")) && fly.speech().equals("siema"), "zły dymek");
        helper.startSequence()
            .thenWaitUntil(() -> helper.assertTrue(fly.order() == FlyBody.Order.STAY, "leci"))
            .thenExecute(() -> {
                leave(player);
                helper.assertTrue(fly.position().distanceTo(player.getEyePosition()) < 2.6, "nie doleciała do gracza");
            })
            .thenWaitUntil(() -> helper.assertTrue(fly.speech().isEmpty(), "dymek nie znika"))
            .thenSucceed();
    }

    /** Je tylko z polecenia mózgu i tylko z ręki gracza obok; po jednej sztuce. */
    @GameTest(template = ROOM, batch = ALONE + "_8", timeoutTicks = 200)
    public static void je_z_reki_na_polecenie(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 2.5, 5.5, true);
        ServerPlayer player = player(helper, 5.5, 1.0, 7.0);
        player.getAbilities().instabuild = false;
        JsonObject eat = order("eat", "player", player.getUUID().toString());
        helper.assertFalse(MuchaServer.obey(fly, eat), "je z pustej ręki");
        player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(Items.SUGAR, 5));
        fly.interact(player, InteractionHand.MAIN_HAND);
        helper.assertTrue(player.getMainHandItem().getCount() == 5, "zjadła bez decyzji mózgu");
        fly.hurt(fly.damageSources().generic(), 2.0F);
        helper.assertTrue(fly.getHealth() == fly.getMaxHealth(), "cios obniżył HP");
        helper.assertTrue(MuchaServer.obey(fly, eat) && player.getMainHandItem().getCount() == 4, "nie zjadła");
        helper.assertTrue(fly.getHealth() == fly.getMaxHealth(), "posiłek zmienił HP");
        player.setItemInHand(InteractionHand.MAIN_HAND, Items.HONEY_BOTTLE.getDefaultInstance());
        helper.assertTrue(MuchaServer.obey(fly, eat) && player.getMainHandItem().is(Items.GLASS_BOTTLE), "nie oddała butelki");
        player.setItemInHand(InteractionHand.MAIN_HAND, Items.STICK.getDefaultInstance());
        helper.assertFalse(MuchaServer.obey(fly, eat), "zjadła patyk");
        player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(Items.SUGAR, 5));
        Vec3 far = at(helper, 5.5, 1.0, 5.5).add(0.0, 0.0, 9.0);
        player.moveTo(far.x, far.y, far.z);
        helper.assertFalse(MuchaServer.obey(fly, eat), "zjadła z daleka");
        for (String kind : new String[] {"happy", "angry", "refuse"}) helper.assertTrue(MuchaServer.obey(fly, order("emote", "mood", kind)), kind);
        helper.assertFalse(MuchaServer.obey(fly, order("emote", "mood", "inne")), "nieznany gest");
        leave(player);
        helper.succeed();
    }

    /** Słodkie w świecie: widzi je, a zjada tylko na polecenie i tylko z bliska. */
    @GameTest(template = ROOM, batch = ALONE + "_12", timeoutTicks = 200)
    public static void je_slodkie_ze_swiata(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 1.0, 5.5, true);
        JsonObject eat = order("type", "type", "eat"); // bez gracza: z ziemi albo krzaka
        helper.assertTrue(foods(fly).isEmpty() && !MuchaServer.obey(fly, eat), "czuje słodkie, którego nie ma");

        ItemEntity sugar = drop(helper, new ItemStack(Items.SUGAR, 2), 5.5, 1.0, 6.5);
        ItemEntity gold = drop(helper, new ItemStack(Items.GOLDEN_APPLE), 5.5, 1.0, 5.0);
        JsonObject row = foods(fly).getFirst();
        helper.assertTrue(foods(fly).size() == 1 && Math.abs(row.get("azimuth").getAsDouble()) < 5.0
            && row.get("rise").getAsDouble() < 0.0 && row.get("food").getAsBoolean(), "zły opis cukru: " + row);
        helper.assertTrue(MuchaServer.obey(fly, eat) && sugar.getItem().getCount() == 1, "nie zjadła z ziemi");
        helper.assertTrue(MuchaServer.obey(fly, eat) && sugar.isRemoved(), "cukier nie zniknął");
        helper.assertTrue(!MuchaServer.obey(fly, eat) && gold.isAlive(), "zjadła złote jabłko");

        ItemEntity far = drop(helper, new ItemStack(Items.SUGAR), 5.5, 1.0, 9.5);
        helper.assertTrue(foods(fly).size() == 1 && !MuchaServer.obey(fly, eat), "je z daleka");
        for (int x = 0; x < 11; x++) for (int y = 1; y < 8; y++) helper.setBlock(x, FLOOR + y, 8, Blocks.STONE);
        helper.assertTrue(foods(fly).isEmpty(), "widzi słodkie przez ścianę");
        far.discard();
        gold.discard();

        BlockPos spot = new BlockPos(5, FLOOR + 1, 7);
        BlockState bush = Blocks.SWEET_BERRY_BUSH.defaultBlockState();
        BlockState hive = Blocks.BEEHIVE.defaultBlockState();
        BlockState[][] bites = { // przed kęsem i po nim
            {bush.setValue(SweetBerryBushBlock.AGE, 3), bush.setValue(SweetBerryBushBlock.AGE, 1)},
            {Blocks.CAKE.defaultBlockState(), Blocks.CAKE.defaultBlockState().setValue(CakeBlock.BITES, 1)},
            {Blocks.CAKE.defaultBlockState().setValue(CakeBlock.BITES, CakeBlock.MAX_BITES), Blocks.AIR.defaultBlockState()},
            {hive.setValue(BeehiveBlock.HONEY_LEVEL, 5), hive.setValue(BeehiveBlock.HONEY_LEVEL, 4)},
        };
        for (BlockState[] bite : bites) {
            helper.setBlock(new BlockPos(5, FLOOR, 7), Blocks.DIRT);
            helper.setBlock(spot, bite[0]);
            fly.nextSweetTick = 0; // bez czekania na następne szukanie
            helper.assertTrue(foods(fly).size() == 1, "nie widzi: " + bite[0]);
            helper.assertTrue(MuchaServer.obey(fly, eat) && helper.getBlockState(spot).equals(bite[1]),
                "zły kęs: " + bite[0] + " -> " + helper.getBlockState(spot));
        }
        helper.setBlock(spot, bites[0][1]);
        fly.nextSweetTick = 0;
        helper.assertTrue(foods(fly).isEmpty(), "czuje krzak bez jagód");
        helper.assertTrue(fly.isInvulnerableTo(fly.damageSources().sweetBerryBush()), "krzak ją rani");
        helper.succeed();
    }

    private static List<JsonObject> foods(FlyBody fly) {
        List<JsonObject> found = new ArrayList<>();
        for (JsonElement element : Senses.vision(fly, 4).getAsJsonArray("objects")) {
            JsonObject row = element.getAsJsonObject();
            if (row.get("kind").getAsString().equals("food")) found.add(row);
        }
        return found;
    }

    private static ItemEntity drop(GameTestHelper helper, ItemStack stack, double x, double y, double z) {
        Vec3 where = at(helper, x, y, z);
        ItemEntity item = new ItemEntity(helper.getLevel(), where.x, where.y, where.z, stack, 0.0, 0.0, 0.0);
        helper.getLevel().addFreshEntity(item);
        return item;
    }

    /** Nawet po silnym trafieniu ta sama Mucha przekazuje bodziec i nie czeka na odrodzenie. */
    @GameTest(template = ROOM, batch = ALONE + "_9", timeoutTicks = 300)
    public static void czuje_cios_bez_smierci(GameTestHelper helper) {
        MinecraftServer server = helper.getLevel().getServer();
        FlyBody fly = MuchaServer.summon(helper.getLevel(), at(helper, 5.5, 3.0, 5.5));
        MuchaServer.setManual(true);
        try {
            helper.assertTrue(fly.hurt(fly.damageSources().generic(), 100.0F), "odrzucony cios");
            helper.assertTrue(fly.isAlive() && fly.getHealth() == fly.getMaxHealth(), "utrata życia");
            helper.assertTrue(fly.report.sample(false, true, false, false).has("hitAge"), "brak trafienia w panelu");
            helper.assertTrue(Senses.of(fly).get("hurt").getAsBoolean(), "brak bodźca w senses");
            helper.assertTrue(Senses.vision(fly, 4).has("hurt"), "brak bodźca w vision");
            helper.assertFalse(Senses.vision(fly, 4).has("hurt"), "powtórzony bodziec");
            helper.assertFalse(fly.hurt(fly.damageSources().generic(), 1.0F), "zniknęła przerwa między ciosami");
            helper.assertTrue(fly.takeBump() == null && fly.takeHurt() == null, "sygnał po odrzuconym ciosie");
            fly.setHealth(0.0F);
            fly.die(fly.damageSources().generic());
            helper.assertTrue(fly.isAlive() && fly.getHealth() == fly.getMaxHealth(), "śmierć bezpośrednia");
            var registries = helper.getLevel().registryAccess();
            CompoundTag saved = MuchaServer.data(server).save(new CompoundTag(), registries);
            helper.assertFalse(MuchaServer.Registered.load(saved, registries).waiting(), "zapisano odrodzenie");
        } finally {
            MuchaServer.setManual(false);
        }
        helper.startSequence()
            .thenIdle(25)
            .thenExecute(() -> {
                helper.assertTrue(fly.hurt(fly.damageSources().inFire(), 8.0F), "brak trafienia ogniem");
                helper.assertTrue(fly.takeBump() != null && fly.takeBump() == null, "zły sygnał ognia");
                helper.assertTrue(fly.getHealth() == fly.getMaxHealth(), "ogień obniżył HP");
            })
            .thenIdle(205)
            .thenExecute(() -> {
                helper.assertTrue(MuchaServer.body(server) == fly && !MuchaServer.data(server).waiting(),
                    "zastąpiono ciało lub zaplanowano odrodzenie");
                forget(helper, fly);
            })
            .thenSucceed();
    }

    @GameTest(template = ROOM)
    public static void wraca_znad_pustki(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 3.0, 5.5, true);
        int bottom = fly.level().getMinBuildHeight();
        fly.setPos(fly.getX(), bottom - 70.0, fly.getZ());
        fly.onBelowWorld();
        helper.assertTrue(fly.isAlive() && fly.getHealth() == fly.getMaxHealth(), "utrata życia w pustce");
        helper.assertTrue(fly.getY() > bottom && fly.getDeltaMovement().equals(Vec3.ZERO), "nie wróciła nad mapę");
        helper.assertTrue(fly.takeBump() != null && fly.takeBump() == null, "brak lub powtórzenie sygnału");
        helper.succeed();
    }

    // ---- tryb neuronów -----------------------------------------------------

    private static final boolean NEURONS = "1".equals(System.getenv("MUCHA_TEST_NEURONY"));

    private static FlyBody.Steering steering(double turn, boolean land, boolean takeoff) {
        return new FlyBody.Steering((float) turn, 1.0F, 0.0F, 0.0F, land, takeoff);
    }

    /** Skręca i leci tak, jak każą neurony, a gdy zamilkną, zawisa. */
    @GameTest(template = ROOM, timeoutTicks = 200)
    public static void leci_tam_gdzie_skreca(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 3.0, 5.5, true);
        helper.startSequence()
            .thenExecuteFor(5, () -> fly.steer(steering(1.0, false, false)))
            .thenExecute(() -> helper.assertTrue(fly.getYRot() > 20.0F && fly.order() == FlyBody.Order.STEER, "nie skręca w prawo"))
            .thenExecuteFor(10, () -> fly.steer(steering(-1.0, false, false)))
            .thenExecute(() -> helper.assertTrue(fly.getYRot() < 0.0F, "nie skręca w lewo"))
            .thenIdle(25)
            .thenExecute(() -> helper.assertTrue(fly.order() == FlyBody.Order.STAY, "leci bez mózgu"))
            .thenSucceed();
    }

    /** Gdy neurony ścigają coś, co leży niżej, ciało leci też w dół; bez celu trzyma wysokość. */
    @GameTest(template = ROOM, timeoutTicks = 200)
    public static void leci_do_tego_co_ma_przed_oczami(GameTestHelper helper) {
        FlyBody low = fly(helper, 3.5, 4.0, 1.5, true);
        FlyBody level = fly(helper, 7.5, 4.0, 1.5, true);
        double start = low.getY();
        helper.startSequence()
            .thenExecuteFor(12, () -> {
                low.steer(new FlyBody.Steering(0.0F, 0.0F, 1.0F, 0.0F, false, false, 1.0F, -3.0F));
                level.steer(new FlyBody.Steering(0.0F, 0.0F, 1.0F, 0.0F, false, false, 0.0F, -3.0F));
            })
            .thenExecute(() -> helper.assertTrue(low.getY() < start - 0.8 && level.getY() > start - 0.3,
                "wysokość: " + (low.getY() - start) + " i " + (level.getY() - start)))
            .thenSucceed();
    }

    @GameTest(template = ROOM, timeoutTicks = 400)
    public static void siedzi_dopoki_neurony_nie_kaza_wstac(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 1.0, 5.5, true);
        Vec3 start = fly.position();
        fly.land();
        helper.startSequence()
            .thenWaitUntil(() -> helper.assertTrue(fly.onGround(), "nie siedzi"))
            .thenExecuteFor(20, () -> fly.steer(steering(1.0, false, false)))
            .thenExecute(() -> helper.assertTrue(fly.onGround() && fly.position().distanceTo(start) < 0.3, "sama wstała"))
            .thenExecute(() -> helper.assertTrue(Math.abs(fly.getYRot()) > 45.0F, "nie obraca się na ziemi"))
            .thenExecute(() -> fly.steer(steering(0.0, false, true)))
            .thenWaitUntil(() -> helper.assertTrue(!fly.onGround() && fly.getY() > start.y + 0.5, "nie wystartowała"))
            .thenExecute(() -> fly.steer(steering(0.0, true, false)))
            .thenWaitUntil(() -> helper.assertTrue(fly.onGround() && fly.order() == FlyBody.Order.LAND, "nie usiadła"))
            .thenSucceed();
    }

    /** Zagrożenie z lewej: skręt w prawo i szybki odlot. */
    @GameTest(template = ROOM, timeoutTicks = 200)
    public static void ucieka_w_bok(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 1.0, 5.5, true);
        Vec3 start = fly.position();
        helper.startSequence()
            .thenIdle(5)
            .thenExecute(() -> fly.steer(new FlyBody.Steering(0.0F, 0.0F, 0.0F, 1.0F, true, true)))
            .thenIdle(8)
            .thenExecute(() -> {
                helper.assertTrue(fly.isFleeing() && fly.getYRot() > 80.0F, "zły kierunek: " + fly.getYRot());
                helper.assertTrue(fly.position().distanceTo(start) > 1.0, "za wolno");
            })
            .thenSucceed();
    }

    @GameTest(template = ROOM, timeoutTicks = 300)
    public static void nie_wlatuje_w_sciane(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 2.5, 3.5, true);
        for (int x = 0; x < 11; x++) for (int y = 1; y < 8; y++) helper.setBlock(x, FLOOR + y, 8, Blocks.STONE);
        double wall = helper.absoluteVec(new Vec3(0.0, 0.0, 8.0)).z;
        helper.startSequence()
            .thenExecuteFor(120, () -> {
                fly.steer(steering(0.0, false, true));
                boolean stuck = helper.getLevel().getBlockState(fly.blockPosition()).is(Blocks.STONE);
                helper.assertFalse(stuck || fly.getZ() > wall && fly.getY() < helper.absoluteVec(new Vec3(0.0, FLOOR + 8.0, 0.0)).y, "w ścianie");
            })
            .thenSucceed();
    }

    /** Oczy podają kierunek, odległość i szybkość zbliżania, ale nie widzą przez ściany. */
    @GameTest(template = ROOM, batch = ALONE + "_10")
    public static void oczy_mierza_otoczenie(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 1.0, 5.5, true);
        ServerPlayer player = player(helper, 1.5, 1.0, 5.5);
        player.setItemInHand(InteractionHand.MAIN_HAND, Items.SUGAR.getDefaultInstance());
        Senses.vision(fly, 4);
        Vec3 nearer = at(helper, 2.5, 1.0, 5.5);
        player.moveTo(nearer.x, nearer.y, nearer.z);
        JsonObject vision = Senses.vision(fly, 4);
        JsonObject seen = vision.getAsJsonArray("objects").get(0).getAsJsonObject();
        helper.assertTrue(Math.abs(seen.get("azimuth").getAsDouble() - 90.0) < 5.0, "gracz ma być po prawej: " + seen);
        helper.assertTrue(Math.abs(seen.get("closing").getAsDouble() - 5.0) < 0.5, "zła szybkość: " + seen);
        helper.assertTrue(seen.get("food").getAsBoolean() && !vision.has("hurt"), "zły opis: " + vision);
        Vec3 behind = at(helper, 5.5, 1.0, 1.5);
        player.moveTo(behind.x, behind.y, behind.z);
        fly.hurt(fly.damageSources().playerAttack(player), 100.0F);
        helper.assertTrue(fly.isAlive() && fly.getHealth() == fly.getMaxHealth(), "cios gracza obniżył HP");
        double from = Senses.vision(fly, 4).get("hurt").getAsDouble();
        helper.assertTrue(Math.abs(from) > 170.0 && !Senses.vision(fly, 4).has("hurt"), "cios ma być od tyłu i raz");
        for (int x = 0; x < 11; x++) for (int y = 1; y < 8; y++) helper.setBlock(x, FLOOR + y, 3, Blocks.STONE);
        helper.assertTrue(Senses.vision(fly, 4).getAsJsonArray("objects").isEmpty(), "widzi przez ścianę");
        JsonObject still = Senses.vision(fly, 4);
        double clock = still.get("clock").getAsDouble();
        helper.assertTrue(still.get("spin").getAsDouble() == 0.0 && clock >= 0.0 && clock < 1.0, "zły spin albo clock: " + still);
        fly.setYRot(fly.getYRot() - 18.0F);
        helper.assertTrue(Math.abs(Senses.vision(fly, 4).get("spin").getAsDouble() + 90.0) < 0.1, "zła szybkość obrotu");
        leave(player);
        helper.succeed();
    }

    /** Prawdziwy mózg: podlatuje do stojącego gracza, ucieka przed biegnącym, je cukier z ręki i sama znajduje leżący. */
    @GameTest(template = ROOM, batch = ALONE + "_11", timeoutTicks = 10_000_000)
    public static void prawdziwe_neurony(GameTestHelper helper) {
        if (!NEURONS) {
            helper.succeed();
            return;
        }
        // Otwarta łąka wysoko nad pokojem: pokój ma ściany, przez które nic nie widać.
        Vec3 start = at(helper, 5.5, 41.0, 5.5);
        BlockPos middle = BlockPos.containing(start).below();
        for (BlockPos pos : BlockPos.betweenClosed(middle.offset(-32, 0, -32), middle.offset(32, 0, 32))) {
            helper.getLevel().setChunkForced(pos.getX() >> 4, pos.getZ() >> 4, true);
            helper.getLevel().setBlock(pos, Blocks.GRASS_BLOCK.defaultBlockState(), 2);
        }
        FlyBody fly = MuchaServer.summon(helper.getLevel(), start.add(0.0, 2.0, 0.0));
        ServerPlayer player = helper.makeMockServerPlayerInLevel();
        player.moveTo(start.x, start.y, start.z);
        player.getAbilities().instabuild = false;
        int[] states = new int[4];
        int[] stage = {0};
        int[] ticks = {0};
        double[] closest = {99.0};
        ItemEntity[] lying = {null};
        StringBuilder track = new StringBuilder();
        helper.startSequence().thenWaitUntil(() -> {
            LockSupport.parkNanos(48_000_000L); // mózg żyje w prawdziwym czasie, więc gra też musi
            ticks[0]++;
            if (ticks[0] % 40 == 0 && stage[0] > 0) {
                Mucha.LOG.info("NEURONY stan: etap {}, {}, na ziemi {}, kierunek do gracza {}, odległość {}, wysokość {}, widzi {}",
                    stage[0], fly.order(), fly.onGround(), Math.round(Senses.azimuth(fly, player.position())),
                    Math.round(fly.distanceTo(player)), Math.round(Senses.altitude(fly)), fly.hasLineOfSight(player));
            }
            // Zwykłe fail() w thenWaitUntil znaczy „czekaj dalej”, więc test wisiałby bez końca.
            if (ticks[0] > (stage[0] == 4 ? 1200 : 900))
                throw new IllegalStateException("etap neuronów " + stage[0] + ", najbliżej " + closest[0]);
            double distance = fly.distanceTo(player);
            boolean done = switch (stage[0]) {
                case 0 -> fly.order() == FlyBody.Order.STEER; // połączona i steruje nią sieć
                case 1 -> { // gracz stoi 9 kratek w lewo od kierunku lotu
                    if (ticks[0] == 1) {
                        Vec3 left = fly.position().add(Vec3.directionFromRotation(0.0F, fly.getYRot() - 70.0F).scale(9.0));
                        player.moveTo(left.x, start.y, left.z);
                    }
                    double now = fly.distanceTo(player);
                    closest[0] = Math.min(closest[0], now);
                    if (ticks[0] % 20 == 1) track.append(String.format(" %.0f", now));
                    yield now < 4.0;
                }
                case 2 -> { // gracz biegnie prosto na nią
                    if (ticks[0] == 1 || distance < 0.6) {
                        Vec3 away = fly.position().add(Vec3.directionFromRotation(0.0F, fly.getYRot() + 40.0F).scale(10.0));
                        player.moveTo(away.x, start.y, away.z);
                    }
                    Vec3 step = fly.position().subtract(player.position()).normalize().scale(0.28);
                    player.moveTo(player.getX() + step.x, player.getY() + step.y, player.getZ() + step.z);
                    yield ticks[0] > 10 && fly.isFleeing();
                }
                case 3 -> { // cukier pod nosem
                    if (ticks[0] == 1) player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(Items.SUGAR, 16));
                    player.moveTo(fly.getX() + 1.2, fly.getY(), fly.getZ());
                    fly.interact(player, InteractionHand.MAIN_HAND);
                    yield player.getMainHandItem().getCount() < 16;
                }
                case 4 -> { // gracz odszedł, a cukier leży na trawie 6 kratek dalej
                    if (ticks[0] == 1) {
                        player.setItemInHand(InteractionHand.MAIN_HAND, ItemStack.EMPTY);
                        player.moveTo(start.x, start.y, start.z + 18.0);
                        Vec3 there = fly.position().add(Vec3.directionFromRotation(0.0F, fly.getYRot() + 60.0F).scale(6.0));
                        lying[0] = new ItemEntity(helper.getLevel(), there.x, start.y, there.z, new ItemStack(Items.SUGAR, 16), 0.0, 0.0, 0.0);
                        lying[0].setNeverPickUp();
                        helper.getLevel().addFreshEntity(lying[0]);
                    }
                    if (lying[0].getItem().getCount() == 16) yield false;
                    lying[0].discard();
                    yield true;
                }
                case 5 -> { // pół minuty zwykłego życia obok stojącego gracza
                    if (ticks[0] == 1) {
                        player.setItemInHand(InteractionHand.MAIN_HAND, ItemStack.EMPTY);
                        player.moveTo(start.x, start.y, start.z);
                    }
                    states[fly.isFleeing() ? 0 : fly.onGround() ? 1 : distance < 5.0 ? 2 : 3]++;
                    if (ticks[0] == 600) {
                        Mucha.LOG.info("NEURONY przez 30 s: ucieka {}%, siedzi {}%, leci blisko gracza {}%, leci dalej {}%",
                            states[0] / 6, states[1] / 6, states[2] / 6, states[3] / 6);
                    }
                    yield ticks[0] >= 600;
                }
                default -> true;
            };
            if (done && stage[0] < 6) {
                Mucha.LOG.info("NEURONY etap {} po {} s, odległość {}, droga co 1 s:{}", stage[0], ticks[0] / 20.0, fly.distanceTo(player), track);
                stage[0]++;
                ticks[0] = 0;
            }
            helper.assertTrue(stage[0] == 6, "etap neuronów " + stage[0]);
        }).thenExecute(() -> {
            leave(player);
            forget(helper, fly);
        }).thenSucceed();
    }

    /** Ton o znanej wysokości, pocięty tak jak nagranie od mózgu. */
    static JsonObject[] tone(double seconds, int number) {
        ByteBuffer sound = ByteBuffer.allocate((int) (seconds * Voice.RATE) * Short.BYTES).order(ByteOrder.LITTLE_ENDIAN);
        for (int i = 0; sound.hasRemaining(); i++) sound.putShort((short) (1500 * Math.sin(2 * Math.PI * 440 * i / Voice.RATE)));
        byte[] all = sound.array();
        JsonObject[] parts = new JsonObject[(all.length + VOICE_PART - 1) / VOICE_PART];
        for (int i = 0; i < parts.length; i++) {
            JsonObject part = new JsonObject();
            part.addProperty("type", "voice");
            part.addProperty("id", number);
            part.addProperty("part", i);
            part.addProperty("last", i == parts.length - 1);
            part.addProperty("audio", Base64.getEncoder().encodeToString(Arrays.copyOfRange(all, i * VOICE_PART, Math.min(all.length, (i + 1) * VOICE_PART))));
            parts[i] = part;
        }
        return parts;
    }

    /** Podsłuchuje, co Mucha miałaby powiedzieć, i udaje, że ktoś jej słucha. */
    private static final class Ear implements Voice.Speaker {
        private short[] heard = {};

        @Override
        public boolean heard(FlyBody fly) {
            return true;
        }

        @Override
        public void play(FlyBody fly, short[] audio) {
            heard = audio;
        }

        @Override
        public void stop() {}
    }

    @GameTest(template = ROOM, batch = ALONE + "_9")
    public static void obraz_z_oczu(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 1.0, 5.5, true);
        ServerPlayer player = player(helper, 2.5, 1.0, 5.5); // po prawej
        try {
            Eyes.image(fly, 4);
            String still = Eyes.image(fly, 4);
            helper.assertTrue(Eyes.pixel(still, 0, 90, 0) < Eyes.pixel(still, 0, -90, 0), "gracz ma być ciemną plamą po prawej");
            for (int right = -180; right < 180; right += 15) {
                helper.assertTrue(Eyes.pixel(still, 1, right, -30) == 0 && Eyes.pixel(still, 2, right, -30) == 0, "stoi, a obraz się rusza");
            }
            fly.setYRot(fly.getYRot() + 18.0F); // 90 stopni na sekundę w prawo, więc świat ucieka w lewo
            String turned = Eyes.image(fly, 4);
            helper.assertTrue(Math.abs(Eyes.pixel(turned, 1, 0, -30) + 90) <= 4, "zły obrót: " + Eyes.pixel(turned, 1, 0, -30));
            helper.assertTrue(Math.abs(Eyes.pixel(turned, 1, 105, -30) + 90) <= 4, "zły obrót z boku");
            fly.setPos(fly.position().add(0.0, 0.5, 0.0)); // w górę, więc ziemia ucieka w dół
            helper.assertTrue(Eyes.pixel(Eyes.image(fly, 4), 2, 0, -30) < -10, "nie widać wznoszenia");
        } finally {
            leave(player); // zostawiony gracz ściągałby muchy z innych testów
        }
        helper.succeed();
    }

    @GameTest(template = ROOM, batch = ALONE + "_8")
    public static void sklada_glos_z_kawalkow(GameTestHelper helper) {
        FlyBody fly = fly(helper, 5.5, 1.0, 5.5, true);
        Voice.Speaker before = Voice.speaker();
        Ear ear = new Ear();
        Voice.setSpeaker(ear);
        try {
            JsonObject[] parts = tone(1.0, 1);
            helper.assertTrue(parts.length > 2, "za krótkie nagranie na test");
            for (JsonObject part : parts) helper.assertTrue(MuchaServer.obey(fly, part), "odrzucony kawałek");
            helper.assertTrue(ear.heard.length == Voice.RATE && ear.heard[27] > 1400, "złe nagranie: " + ear.heard.length);
            // Zgubiony kawałek, inne nagranie w środku i śmieci: cisza zamiast trzasków.
            ear.heard = new short[0];
            for (int i = 0; i < parts.length; i++) if (i != 1) MuchaServer.obey(fly, parts[i]);
            JsonObject[] other = tone(1.0, 2);
            for (int i = 0; i < parts.length; i++) MuchaServer.obey(fly, (i == 1 ? other : parts)[i]);
            JsonObject bad = parts[0].deepCopy();
            bad.addProperty("audio", "to nie jest base64!");
            helper.assertFalse(MuchaServer.obey(fly, bad), "przyjęto śmieci");
            helper.assertFalse(MuchaServer.obey(fly, order("voice", "audio", "")), "przyjęto puste");
            helper.assertTrue(ear.heard.length == 0, "odtworzono zepsute nagranie");
            // Bez Simple Voice Chat nic się nie psuje.
            Voice.setSpeaker(null);
            for (JsonObject part : tone(0.1, 3)) MuchaServer.obey(fly, part);
            helper.assertFalse(Voice.heard(fly), "ktoś słyszy bez voice chatu");
        } finally {
            Voice.setSpeaker(before);
        }
        helper.succeed();
    }

    @GameTest(template = ROOM, batch = ALONE + "_7")
    public static void gracz_raz_dowiaduje_sie_o_nauce(GameTestHelper helper) {
        ServerPlayer player = player(helper, 5.5, 1.0, 5.5);
        MuchaServer.Registered data = MuchaServer.data(player.server);
        helper.assertFalse(data.tell(player.getUUID()), "nie powiedziano przy wejściu");
        var registries = helper.getLevel().registryAccess();
        helper.assertFalse(MuchaServer.Registered.load(data.save(new CompoundTag(), registries), registries).tell(player.getUUID()), "zapomniano po restarcie");
        leave(player);
        helper.succeed();
    }

    @GameTest(template = ROOM)
    public static void most_nie_wysyla_tokena_bez_szyfrowania(GameTestHelper helper) {
        String good = "AB:".repeat(31) + "ab";
        new BridgeClient(BridgeClient.LOCAL, 1, "", "token", "test").stop();
        new BridgeClient("203.0.113.5", 1, good, "token", "test").stop();
        refused(helper, "203.0.113.5", "");
        refused(helper, "mucha.example", "");
        refused(helper, "127.0.0.1.example", "");
        refused(helper, "203.0.113.5", "abcd");
        refused(helper, "zly adres", good);
        refused(helper, "", good);
        helper.succeed();
    }

    private static void refused(GameTestHelper helper, String address, String certificate) {
        try {
            new BridgeClient(address, 1, certificate, "token", "test").stop();
        } catch (IllegalArgumentException expected) {
            return;
        }
        helper.fail("przyjęto: " + address + " " + certificate);
    }

    /** Przy szyfrowanym moście z test_moda.py: inny odcisk niż prawdziwy nie może się połączyć. */
    @GameTest(template = ROOM, timeoutTicks = 10_000_000)
    public static void most_odrzuca_obcy_certyfikat(GameTestHelper helper) {
        if (MuchaConfig.certificate().isEmpty()) {
            helper.succeed();
            return;
        }
        BridgeClient client = new BridgeClient(MuchaConfig.address(), MuchaConfig.port(), "0".repeat(64), MuchaConfig.token(), "obcy");
        client.start();
        long deadline = System.nanoTime() + 20_000_000_000L;
        helper.startSequence().thenWaitUntil(() -> {
            if (System.nanoTime() > deadline) return;
            helper.assertTrue(client.problem().contains("inny certyfikat"), "jeszcze nie odrzucił");
        }).thenExecute(() -> {
            String problem = client.problem();
            boolean connected = client.connected();
            client.stop();
            helper.assertTrue(problem.contains("inny certyfikat") && !connected, "obcy certyfikat: " + problem);
        }).thenSucceed();
    }

    /**
     * Prawdziwy most Muchy po drugiej stronie, uruchamia go test_moda.py. Etap zapisany w pliku mówi
     * Pythonowi, co teraz wysłać. Od etapu 5 decyduje już prawdziwy mózg Muchy. Bez zmiennej MUCHA_TEST_PLIK test nic nie sprawdza.
     */
    @GameTest(template = ROOM, batch = ALONE + "_2", timeoutTicks = 10_000_000)
    public static void prawdziwy_most(GameTestHelper helper) {
        String file = System.getenv("MUCHA_TEST_PLIK");
        if (file == null || NEURONS) {
            Mucha.LOG.warn("Próba z mostem pominięta, uruchamia ją test_moda.py");
            helper.succeed();
            return;
        }
        FlyBody fly = MuchaServer.summon(helper.getLevel(), at(helper, 3.5, 3.0, 3.5));
        Vec3 target = at(helper, 8.5, 5.0, 8.5);
        long deadline = System.nanoTime() + 90_000_000_000L; // ten serwer liczy ticki szybciej niż zegar
        int[] stage = {0};
        ServerPlayer[] player = {null};
        Voice.Speaker before = Voice.speaker();
        Ear ear = new Ear();
        boolean[] bubble = {false}; // znika, zanim dojdzie głos, bo ticki idą tu szybciej
        Voice.setSpeaker(ear);
        helper.startSequence().thenWaitUntil(() -> {
            if (System.nanoTime() > deadline) return;
            boolean done = switch (stage[0]) {
                case 0 -> fly.isAwake();
                case 1 -> fly.order() == FlyBody.Order.STAY && fly.position().distanceTo(target) < 1.5;
                case 2 -> fly.onGround() && !fly.isAsleep();
                case 3 -> fly.isAsleep() && fly.onGround() && !MuchaServer.connected();
                case 4 -> fly.isAwake() && !fly.isAsleep();
                // Mózg widzi gracza i sam każe lecieć, potem słyszy czat i odpowiada.
                case 5 -> {
                    if (player[0] == null) player[0] = player(helper, 5.5, 1.0, 5.5);
                    yield fly.order() == FlyBody.Order.FLY;
                }
                case 6 -> {
                    NeoForge.EVENT_BUS.post(new ServerChatEvent(player[0], "mucha zyrafka", Component.literal("mucha zyrafka")));
                    yield true;
                }
                // Dymek, a zaraz po nim głos, bo mod zgłosił słuchacza.
                case 7 -> {
                    if (!fly.speech().isEmpty()) bubble[0] = true;
                    yield bubble[0] && ear.heard.length > Voice.RATE / 4;
                }
                // Gracz podaje cukier, aż sieć zdecyduje się zjeść.
                case 8 -> {
                    if (!player[0].getMainHandItem().is(Items.SUGAR)) { // paczki modów dają książkę na start
                        player[0].getAbilities().instabuild = false;
                        player[0].setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(Items.SUGAR, 16));
                    }
                    Vec3 beside = fly.position();
                    player[0].moveTo(beside.x + 1.0, beside.y, beside.z);
                    fly.interact(player[0], InteractionHand.MAIN_HAND);
                    yield player[0].getMainHandItem().getCount() < 16;
                }
                case 9 -> {
                    if (!fly.speech().equals("nakarmiona")) yield false;
                    command(player[0].createCommandSourceStack().withPermission(0), "polacz");
                    yield true;
                }
                case 10 -> {
                    if (!fly.speech().equals("polaczone")) yield false;
                    yield fly.hurt(fly.damageSources().playerAttack(player[0]), 1.0F);
                }
                case 11 -> fly.speech().equals("koniec");
                default -> false;
            };
            if (done) write(Path.of(file), ++stage[0], target);
            helper.assertTrue(stage[0] == 12, "etap " + stage[0]);
        }).thenExecute(() -> {
            Voice.setSpeaker(before);
            forget(helper, fly);
            if (player[0] != null) leave(player[0]);
            helper.assertTrue(stage[0] == 12, "90 s bez końca, etap " + stage[0]);
        }).thenSucceed();
    }

    private static void forget(GameTestHelper helper, Entity fly) {
        fly.discard();
        // Nieistniejące ciało, żeby muchy z innych testów nie zostały Muchą.
        MuchaServer.data(helper.getLevel().getServer()).set(new UUID(0, 0));
    }

    private static void write(Path file, int stage, Vec3 target) {
        String text = String.format(java.util.Locale.ROOT,
            "{\"etap\":%d,\"x\":%f,\"y\":%f,\"z\":%f}", stage, target.x, target.y, target.z);
        IOException problem = null;
        for (int attempt = 0; attempt < 100; attempt++) {
            try {
                Path temporary = file.resolveSibling(file.getFileName() + ".tmp");
                Files.writeString(temporary, text);
                Files.move(temporary, file, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
                return;
            } catch (IOException error) { // Windows: Python właśnie czyta ten plik
                problem = error;
                LockSupport.parkNanos(5_000_000L);
            }
        }
        throw new IllegalStateException("nie zapisano etapu " + stage, problem);
    }
}
