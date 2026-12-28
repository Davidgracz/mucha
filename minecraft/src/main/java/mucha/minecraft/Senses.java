package mucha.minecraft;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.Comparator;
import java.util.List;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.Tags;

/**
 * Co Mucha teraz czuje. Tylko opisuje otoczenie: czego chcieć, a czego się bać, rozstrzyga mózg.
 *
 * <p>Zasięgi są te same co w mucha/minecraft_mind.py.
 */
final class Senses {
    static final double PLAYERS = 32.0;
    static final double MONSTERS = 12.0;
    static final int FIRE = 5;
    /** Mucha nie dostaje miejsc dalej od najbliższego gracza, bo zgubiłaby się w niewczytanym świecie. */
    static final double LEASH = 40.0;

    private static final int MAX_PLAYERS = 8;
    private static final int MAX_MONSTERS = 6;
    private static final double FLIGHT = 12.0;
    private static final double SHORTEST = 2.0;
    private static final double CRUISE = 2.0;
    /** Kierunki względem ciała, co 45 stopni w prawo. */
    private static final String[] DIRECTIONS = {
        "ahead", "ahead-right", "right", "back-right", "back", "back-left", "left", "ahead-left",
    };

    private Senses() {}

    static JsonObject of(FlyBody fly) {
        Level level = fly.level();
        JsonObject senses = new JsonObject();
        senses.addProperty("type", "senses");
        senses.addProperty("busy", fly.isBusy());
        senses.addProperty("night", level.isNight());
        senses.addProperty("rain", level.isRainingAt(fly.blockPosition()));

        JsonArray players = new JsonArray();
        for (Player player : near(level.players().stream().filter(Senses::noticeable).toList(), fly, PLAYERS, MAX_PLAYERS)) {
            JsonObject row = new JsonObject();
            row.addProperty("id", player.getUUID().toString());
            row.addProperty("name", player.getGameProfile().getName());
            row.addProperty("distance", player.distanceTo(fly));
            row.addProperty("food", sweet(player.getMainHandItem()) || sweet(player.getOffhandItem()));
            players.add(row);
        }
        senses.add("players", players);

        JsonArray threats = new JsonArray();
        for (LivingEntity monster : near(level.getEntitiesOfClass(LivingEntity.class,
            fly.getBoundingBox().inflate(MONSTERS), entity -> entity instanceof Enemy && entity.isAlive()), fly, MONSTERS, MAX_MONSTERS)) {
            threats.add(threat("monster", monster.position(), fly));
        }
        Vec3 fire = nearestFire(fly);
        if (fire != null) threats.add(threat("fire", fire, fly));
        Vec3 attack = fly.takeHurt();
        senses.addProperty("hurt", attack != null);
        if (attack != null) threats.add(threat("attacker", attack, fly));
        senses.add("threats", threats);

        JsonArray places = new JsonArray();
        for (int i = 0; i < DIRECTIONS.length; i++) {
            Vec3 place = place(fly, Vec3.directionFromRotation(0.0F, fly.getYRot() + 45.0F * i));
            if (place == null) continue;
            JsonObject row = point(place);
            row.addProperty("key", DIRECTIONS[i]);
            places.add(row);
        }
        senses.add("places", places);
        return senses;
    }

    /** Widzowie i niewidzialni są dla Muchy nieobecni. */
    static boolean noticeable(Player player) {
        return player.isAlive() && !player.isSpectator() && !player.isInvisible();
    }

    private static boolean sweet(ItemStack item) {
        return item.is(Items.SUGAR) || item.is(Items.HONEY_BOTTLE) || item.is(Tags.Items.FOODS_FRUIT);
    }

    private static <T extends LivingEntity> List<T> near(List<T> all, FlyBody fly, double range, int limit) {
        return all.stream()
            .filter(entity -> entity.distanceTo(fly) <= range)
            .sorted(Comparator.comparingDouble(entity -> entity.distanceToSqr(fly)))
            .limit(limit)
            .toList();
    }

    private static JsonObject point(Vec3 where) {
        JsonObject row = new JsonObject();
        row.addProperty("x", where.x);
        row.addProperty("y", where.y);
        row.addProperty("z", where.z);
        return row;
    }

    private static JsonObject threat(String kind, Vec3 where, FlyBody fly) {
        JsonObject row = point(where);
        row.addProperty("kind", kind);
        row.addProperty("distance", where.distanceTo(fly.position()));
        return row;
    }

    @Nullable private static Vec3 nearestFire(FlyBody fly) {
        Level level = fly.level();
        return BlockPos.findClosestMatch(fly.blockPosition(), FIRE, FIRE, pos -> {
            if (!level.isLoaded(pos)) return false;
            BlockState state = level.getBlockState(pos);
            return state.is(BlockTags.FIRE) || state.getFluidState().is(FluidTags.LAVA);
        }).map(Vec3::atCenterOf).orElse(null);
    }

    // ---- miejsca -------------------------------------------------------------

    /** Punkt w danym kierunku, do którego prowadzi wolna droga. Null, gdy zaraz jest ściana. */
    @Nullable private static Vec3 place(FlyBody fly, Vec3 direction) {
        Vec3 from = fly.position().add(0.0, 0.3, 0.0);
        Vec3 flat = reach(fly, from, direction);
        if (flat.distanceTo(from) < FLIGHT / 2.0) { // zbocze albo płotek: spróbuj górą
            Vec3 rising = reach(fly, from, direction.add(0.0, 0.7, 0.0).normalize());
            if (rising.distanceTo(from) > flat.distanceTo(from)) flat = rising;
        }
        if (flat.distanceTo(from) < SHORTEST) return null;
        Vec3 ground = clip(fly, flat, flat.subtract(0.0, 24.0, 0.0));
        Vec3 place = flat.y - ground.y > CRUISE * 2.0 ? new Vec3(flat.x, ground.y + CRUISE, flat.z) : flat;
        BlockPos block = BlockPos.containing(place);
        Level level = fly.level();
        if (!level.isLoaded(block) || !level.getWorldBorder().isWithinBounds(block) || level.isOutsideBuildHeight(block)) return null;
        return onLeash(fly, place) ? place : null;
    }

    private static Vec3 reach(FlyBody fly, Vec3 from, Vec3 direction) {
        Vec3 end = clip(fly, from, from.add(direction.scale(FLIGHT + 1.0)));
        return from.add(direction.scale(Math.max(0.0, end.distanceTo(from) - 1.0)));
    }

    private static Vec3 clip(FlyBody fly, Vec3 from, Vec3 to) {
        HitResult hit = fly.level().clip(new ClipContext(from, to, ClipContext.Block.COLLIDER, ClipContext.Fluid.ANY, fly));
        return hit.getType() == HitResult.Type.MISS ? to : hit.getLocation();
    }

    /** Za daleko od graczy wolno już tylko wracać. */
    private static boolean onLeash(FlyBody fly, Vec3 place) {
        double there = Double.MAX_VALUE;
        double here = Double.MAX_VALUE;
        for (Player player : fly.level().players()) {
            there = Math.min(there, player.position().distanceTo(place));
            here = Math.min(here, player.position().distanceTo(fly.position()));
        }
        return there <= LEASH || there < here;
    }

    /** Wolne miejsce tuż przy głowie gracza, najpierw od strony, z której Mucha leci. */
    static Vec3 beside(Player player, FlyBody fly) {
        Vec3 eyes = player.getEyePosition();
        Vec3 toFly = fly.position().subtract(eyes).multiply(1.0, 0.0, 1.0);
        Vec3 side = toFly.lengthSqr() < 0.01 ? new Vec3(1.0, 0.0, 0.0) : toFly.normalize();
        for (int turn : new int[] {0, 45, -45, 90, -90, 135, -135, 180}) {
            Vec3 where = eyes.add(side.yRot((float) Math.toRadians(turn)).scale(1.5));
            if (clip(fly, eyes, where).distanceTo(where) < 0.01) return where;
        }
        return eyes.add(0.0, 0.5, 0.0);
    }
}
