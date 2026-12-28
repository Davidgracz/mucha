package mucha.minecraft;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.UUID;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestAssertException;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.gametest.GameTestHolder;
import net.neoforged.neoforge.gametest.PrefixGameTestTemplate;

/** Testy ciała na serwerze gry: gradlew runGameTestServer. Szablon to pokój 11x9x11 z kamienną podłogą. */
@GameTestHolder(Mucha.ID)
@PrefixGameTestTemplate(false)
public final class FlyTests {
    private static final String ROOM = "pusty";
    /** Testy z jednym, wspólnym dla serwera ciałem Muchy idą po kolei, osobno od reszty. */
    private static final String ALONE = "mucha_sama";

    private FlyTests() {}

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

    /**
     * Prawdziwy most Muchy po drugiej stronie, uruchamia go test_moda.py. Etap zapisany w pliku mówi
     * Pythonowi, co teraz wysłać. Bez zmiennej MUCHA_TEST_PLIK test nic nie sprawdza.
     */
    @GameTest(template = ROOM, batch = ALONE + "_2", timeoutTicks = 10_000_000)
    public static void prawdziwy_most(GameTestHelper helper) {
        String file = System.getenv("MUCHA_TEST_PLIK");
        if (file == null) {
            Mucha.LOG.warn("Próba z mostem pominięta, uruchamia ją test_moda.py");
            helper.succeed();
            return;
        }
        FlyBody fly = MuchaServer.summon(helper.getLevel(), at(helper, 3.5, 3.0, 3.5));
        Vec3 target = at(helper, 8.5, 5.0, 8.5);
        long deadline = System.nanoTime() + 40_000_000_000L; // ten serwer liczy ticki szybciej niż zegar
        int[] stage = {0};
        helper.startSequence().thenWaitUntil(() -> {
            if (System.nanoTime() > deadline) return;
            boolean done = switch (stage[0]) {
                case 0 -> fly.isAwake();
                case 1 -> fly.order() == FlyBody.Order.STAY && fly.position().distanceTo(target) < 1.5;
                case 2 -> fly.onGround() && !fly.isAsleep();
                case 3 -> fly.isAsleep() && fly.onGround() && !MuchaServer.connected();
                case 4 -> fly.isAwake() && !fly.isAsleep();
                default -> false;
            };
            if (done) write(Path.of(file), ++stage[0], target);
            helper.assertTrue(stage[0] == 5, "etap " + stage[0]);
        }).thenExecute(() -> {
            forget(helper, fly);
            helper.assertTrue(stage[0] == 5, "40 s bez końca, etap " + stage[0]);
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
        try {
            Path temporary = file.resolveSibling(file.getFileName() + ".tmp");
            Files.writeString(temporary, text);
            Files.move(temporary, file, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        } catch (IOException error) {
            throw new GameTestAssertException("nie zapisano etapu: " + error);
        }
    }
}
