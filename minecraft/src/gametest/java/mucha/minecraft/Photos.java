package mucha.minecraft;

import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.commands.arguments.EntityAnchorArgument;
import net.minecraft.core.registries.Registries;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.minecraft.world.phys.Vec3;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.client.event.ClientTickEvent;

/** Zdjęcia muchy bez udziału człowieka: gradlew runZdjecia. Wynik: run/zdjecia/screenshots. */
@EventBusSubscriber(modid = Mucha.ID, value = Dist.CLIENT)
final class Photos {
    private static final String[] SCENES = {"lata", "siedzi", "spi", "mowi"};
    private static final int WAIT_TICKS = 60;

    private static boolean creating;
    private static int scene = -1;
    private static int timer;

    private Photos() {}

    @SubscribeEvent
    static void tick(ClientTickEvent.Post event) {
        if (!Boolean.getBoolean("mucha.zdjecia")) return;
        Minecraft game = Minecraft.getInstance();
        if (!creating) {
            if (game.screen == null || game.getOverlay() != null) return;
            creating = true;
            createWorld(game);
            return;
        }
        if (game.player == null || game.level == null || game.screen != null || ++timer < WAIT_TICKS) return;
        timer = 0;
        if (scene >= 0) {
            Screenshot.grab(game.gameDirectory, SCENES[scene] + ".png", game.getMainRenderTarget(),
                message -> Mucha.LOG.info("Zdjęcie: {}", message.getString()));
        }
        if (++scene == SCENES.length) {
            game.stop();
            return;
        }
        String name = SCENES[scene];
        game.options.hideGui = !name.equals("mowi"); // bez interfejsu nie widać też dymka
        game.options.fov().set(name.equals("mowi") ? 50 : 30);
        MinecraftServer server = game.getSingleplayerServer();
        server.execute(() -> pose(server, name));
    }

    private static void createWorld(Minecraft game) {
        game.options.pauseOnLostFocus = false;
        game.options.hideGui = true;
        game.options.fov().set(30);
        game.options.getSoundSourceOptionInstance(SoundSource.MASTER).set(0.0);
        GameRules rules = new GameRules();
        rules.getRule(GameRules.RULE_DAYLIGHT).set(false, null);
        rules.getRule(GameRules.RULE_DOMOBSPAWNING).set(false, null);
        game.createWorldOpenFlows().createFreshLevel(
            "mucha-" + System.currentTimeMillis(),
            new LevelSettings("mucha", GameType.CREATIVE, false, Difficulty.PEACEFUL, true, rules, WorldDataConfiguration.DEFAULT),
            new WorldOptions(1L, false, false),
            registries -> registries.registryOrThrow(Registries.WORLD_PRESET)
                .getHolderOrThrow(WorldPresets.FLAT).value().createWorldDimensions(),
            new TitleScreen());
    }

    private static void pose(MinecraftServer server, String name) {
        ServerLevel level = server.overworld();
        ServerPlayer player = server.getPlayerList().getPlayers().getFirst();
        level.setDayTime(3000);
        level.getEntities(Mucha.FLY.get(), fly -> true).forEach(FlyBody::discard);

        double ground = -60.0;
        FlyBody fly = Mucha.FLY.get().create(level);
        fly.release();
        boolean flying = name.equals("lata");
        Vec3 where = new Vec3(0.5, ground + (flying ? 1.4 : 0.3), 0.5);
        fly.moveTo(where.x, where.y, where.z, 0.0F, 0.0F);
        fly.setYBodyRot(0.0F);
        fly.setYHeadRot(0.0F);
        fly.setAwake(!name.equals("spi"));
        if (name.equals("siedzi")) fly.land();
        level.addFreshEntity(fly);
        if (name.equals("mowi")) fly.speak("no siema, co tam u was? gramy dzisiaj w coś, czy znowu tylko kopiecie dziury w ziemi");

        player.teleportTo(level, 2.1, ground, 2.6, 0.0F, 0.0F);
        player.lookAt(EntityAnchorArgument.Anchor.EYES, new Vec3(0.5, flying ? where.y + 0.15 : ground + (name.equals("mowi") ? 0.9 : 0.15), 0.5));
    }
}
