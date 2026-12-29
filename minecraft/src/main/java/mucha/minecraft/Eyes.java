package mucha.minecraft;

import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/**
 * Obraz świata oczami Muchy: jasność i ruch w 216 kierunkach dookoła (mucha/fly_eyes.py).
 *
 * <p>Niczego nie nazywa i nie wybiera. Co jest graczem, a co ścianą, na obrazie nie widać.
 */
final class Eyes {
    private static final int COLUMNS = 24;
    private static final int ROWS = 9;
    private static final float STEP = 15.0F;
    private static final double RANGE = 24.0;
    /** Prędkość obrazu w °/s przypadająca na jednostkę w bajcie. */
    private static final double UNIT = 2.0;

    /** Skąd patrzyła poprzednio, żeby policzyć ruch obrazu. */
    record Pose(Vec3 eye, float yaw, Map<UUID, Vec3> bodies) {}

    private Eyes() {}

    /** Trzy warstwy po 216 bajtów: jasność, ruch w prawo, ruch w górę. */
    static String image(FlyBody fly, int ticks) {
        Level level = fly.level();
        Pose before = fly.lastLook;
        Vec3 eye = fly.getEyePosition();
        List<LivingEntity> bodies = level.getEntitiesOfClass(LivingEntity.class, fly.getBoundingBox().inflate(RANGE),
            entity -> entity != fly && entity.isAlive() && !entity.isInvisible() && !entity.isSpectator());
        Map<UUID, Vec3> places = new HashMap<>();
        for (LivingEntity entity : bodies) places.put(entity.getUUID(), entity.position());

        int size = COLUMNS * ROWS;
        byte[] image = new byte[3 * size];
        for (int row = 0; row < ROWS; row++) {
            float up = -60.0F + STEP * row;
            for (int column = 0; column < COLUMNS; column++) {
                float right = -180.0F + STEP * column;
                Vec3 to = eye.add(Vec3.directionFromRotation(-up, fly.getYRot() + right).scale(RANGE));
                int i = row * COLUMNS + column;
                double light = sky(level);
                Vec3 seen = null; // null to puste niebo, na którym ruchu nie widać
                Vec3 was = null;
                if (level.hasChunk(Mth.floor(to.x) >> 4, Mth.floor(to.z) >> 4)) { // promień może wyjść pod dno świata
                    BlockHitResult hit = level.clip(new ClipContext(eye, to, ClipContext.Block.VISUAL, ClipContext.Fluid.ANY, fly));
                    // Bariery i podobne bloki są niewidzialne także dla Muchy.
                    if (hit.getType() != HitResult.Type.MISS
                        && level.getBlockState(hit.getBlockPos()).getRenderShape() != RenderShape.INVISIBLE) {
                        seen = was = hit.getLocation();
                        light = brightness(level, hit);
                    }
                }
                double nearest = seen == null ? RANGE * RANGE : seen.distanceToSqr(eye);
                for (LivingEntity entity : bodies) {
                    Optional<Vec3> body = entity.getBoundingBox().clip(eye, to);
                    if (body.isEmpty() || body.get().distanceToSqr(eye) >= nearest) continue;
                    nearest = body.get().distanceToSqr(eye);
                    seen = body.get();
                    light = 0.25 * lit(level, entity.blockPosition());
                    Vec3 old = before == null ? null : before.bodies.get(entity.getUUID());
                    was = old == null ? null : seen.subtract(entity.position().subtract(old));
                }
                image[i] = (byte) Math.round(255.0 * Mth.clamp(light, 0.0, 1.0));
                if (seen == null || was == null || before == null) continue;
                Vec3 then = was.subtract(before.eye);
                image[size + i] = speed(Mth.wrapDegrees(right - azimuth(then, before.yaw)), ticks);
                image[2 * size + i] = speed(up - Math.toDegrees(Math.atan2(then.y, then.horizontalDistance())), ticks);
            }
        }
        fly.lastLook = new Pose(eye, fly.getYRot(), places);
        return Base64.getEncoder().encodeToString(image);
    }

    private static byte speed(double degrees, int ticks) {
        return (byte) Math.round(Mth.clamp(degrees * 20.0 / ticks / UNIT, -127.0, 127.0));
    }

    private static double azimuth(Vec3 to, float yaw) {
        return Math.toDegrees(Math.atan2(-to.x, to.z)) - yaw;
    }

    private static double sky(Level level) {
        return 0.95 * (15 - level.getSkyDarken()) / 15.0;
    }

    private static double lit(Level level, BlockPos pos) {
        return level.getMaxLocalRawBrightness(pos) / 15.0;
    }

    /** Barwa bloku z mapy i światło, które na niego pada. */
    private static double brightness(Level level, BlockHitResult hit) {
        BlockState state = level.getBlockState(hit.getBlockPos());
        int color = state.getMapColor(level, hit.getBlockPos()).col;
        double luma = (0.3 * (color >> 16 & 255) + 0.59 * (color >> 8 & 255) + 0.11 * (color & 255)) / 255.0;
        return luma * lit(level, hit.getBlockPos().relative(hit.getDirection()));
    }

    /** Do testów: jeden bajt obrazu, warstwa 0 to jasność, 1 ruch w prawo, 2 ruch w górę. */
    static int pixel(@Nullable String image, int layer, int right, int up) {
        byte[] raw = Base64.getDecoder().decode(image);
        int i = (up + 60) / 15 * COLUMNS + (right + 180) / 15;
        return layer == 0 ? raw[i] & 255 : (int) (raw[layer * COLUMNS * ROWS + i] * UNIT);
    }
}
