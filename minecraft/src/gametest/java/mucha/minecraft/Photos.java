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
    private static final String[] SCENES = {"lata", "siedzi", "spi", "mowi", "panel", "panel_ruch", "panel_bez_lacza"};
    private static final int WAIT_TICKS = 60;
    private static final int PANEL_TICKS = 20; // panel czyści dane po 45 tickach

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
        if (game.player == null || game.level == null || (game.screen != null && !(scene >= 0 && SCENES[scene].startsWith("panel"))) || ++timer < (scene >= 0 && SCENES[scene].startsWith("panel") ? PANEL_TICKS : WAIT_TICKS)) return;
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
        if (name.equals("panel_ruch")) { // ten sam ekran po naciśnięciu spacji
            game.screen.keyPressed(32, 0, 0);
        }
        if (name.equals("panel_bez_lacza")) game.setScreen(null);
        game.options.hideGui = !name.equals("mowi"); // bez interfejsu nie widać też dymka
        game.options.fov().set(name.equals("mowi") ? 50 : 30);
        MinecraftServer server = game.getSingleplayerServer();
        server.execute(() -> {
            if (name.startsWith("panel")) panel(server, name.equals("panel_bez_lacza"));
            else pose(server, name);
        });
    }

    /** Panel przez prawdziwe pakiety. Bez bota odczyt neuronów jest przykładowy, a obraz z oczu prawdziwy. */
    private static void panel(MinecraftServer server, boolean offline) {
        ServerPlayer player = server.getPlayerList().getPlayers().getFirst();
        if (offline) {
            FlyPanel.open(player);
            return;
        }
        FlyBody fly = MuchaServer.body(server);
        if (fly == null) fly = MuchaServer.summon(player.serverLevel(), player.position().add(2.0, 1.5, 3.0));
        fly.hurt(fly.damageSources().generic(), 1.0F);
        Senses.vision(fly, 4);
        fly.setYRot(fly.getYRot() + 10.0F);
        fly.report.observe(Senses.vision(fly, 4));
        fly.report.brain(com.google.gson.JsonParser.parseString(
            "{\"appetite\":0.83,\"sugar\":0.24,\"activity\":0.07,\"alarm\":0.6,\"hit_signal\":true}").getAsJsonObject());
        com.google.gson.JsonObject data = fly.report.sample(true, true, false, false);
        data.addProperty("hp", Math.round(fly.getHealth() * 10));
        data.addProperty("max", Math.round(fly.getMaxHealth() * 10));
        data.addProperty("mode", "Neurony");
        net.neoforged.neoforge.network.PacketDistributor.sendToPlayer(player, new FlyPanel.Frame(true, data.toString()));
    }

    static void createWorld(Minecraft game) {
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
