package mucha.minecraft;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.tags.BlockTags;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.CakeBlock;
import net.minecraft.world.level.block.CaveVines;
import net.minecraft.world.level.block.SweetBerryBushBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.event.EventHooks;

/**
 * Słodkie rzeczy w świecie: leżące przedmioty, jagody, tort i miód w ulu.
 *
 * <p>Tu jest tylko to, gdzie są i co się z nimi dzieje po zjedzeniu. Czy podlecieć i zjeść, wybiera sieć.
 */
final class Sweets {
    static final double RANGE = 8.0;
    /** Smak czuje jeszcze chwilę po dotknięciu, więc ugryzienie sięga trochę dalej niż dotyk. */
    static final double REACH = 2.5;
    private static final int HEIGHT = 5;
    private static final int MAX_ITEMS = 3;
    private static final int SEARCH_TICKS = 20;

    private Sweets() {}

    record Source(UUID id, AABB box, @Nullable ItemEntity item, @Nullable BlockPos block) {
        double distance(FlyBody fly) {
            return Math.sqrt(box.distanceToSqr(fly.getEyePosition()));
        }

        boolean visible(FlyBody fly) {
            if (item != null) return fly.hasLineOfSight(item);
            Vec3 eyes = fly.getEyePosition();
            BlockHitResult hit = fly.level().clip(new ClipContext(
                eyes, box.getCenter(), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, fly));
            return hit.getType() == HitResult.Type.MISS || hit.getBlockPos().equals(block);
        }
    }

    /** Najbliższe leżące przedmioty i jeden najbliższy blok. */
    static List<Source> near(FlyBody fly) {
        Level level = fly.level();
        List<Source> found = new ArrayList<>();
        level.getEntitiesOfClass(ItemEntity.class, fly.getBoundingBox().inflate(RANGE), item -> item.isAlive() && edible(item.getItem()))
            .stream()
            .filter(item -> item.distanceTo(fly) <= RANGE)
            .sorted(Comparator.comparingDouble(item -> item.distanceToSqr(fly)))
            .limit(MAX_ITEMS)
            .forEach(item -> found.add(new Source(item.getUUID(), item.getBoundingBox(), item, null)));
        if (fly.tickCount >= fly.nextSweetTick) {
            fly.nextSweetTick = fly.tickCount + SEARCH_TICKS;
            fly.sweetBlock = !EventHooks.canEntityGrief(level, fly) ? null
                : BlockPos.findClosestMatch(fly.blockPosition(), (int) RANGE, HEIGHT, pos -> sweet(level, pos)).map(BlockPos::immutable).orElse(null);
        }
        BlockPos block = fly.sweetBlock;
        if (block != null && sweet(level, block)) {
            found.add(new Source(new UUID(0L, block.asLong()), new AABB(block), null, block));
        }
        return found;
    }

    /** Złotych jabłek nie rusza: są za cenne, żeby znikały z ziemi. */
    private static boolean edible(ItemStack stack) {
        return Senses.sweet(stack) && !stack.is(Items.GOLDEN_APPLE) && !stack.is(Items.ENCHANTED_GOLDEN_APPLE);
    }

    private static boolean sweet(Level level, BlockPos pos) {
        if (!level.isLoaded(pos)) return false;
        BlockState state = level.getBlockState(pos);
        return state.is(Blocks.SWEET_BERRY_BUSH) && state.getValue(SweetBerryBushBlock.AGE) >= 2
            || CaveVines.hasGlowBerries(state)
            || state.is(Blocks.CAKE)
            || honey(state) > 0;
    }

    private static int honey(BlockState state) {
        return state.is(BlockTags.BEEHIVES) && state.hasProperty(BlockStateProperties.LEVEL_HONEY)
            ? state.getValue(BlockStateProperties.LEVEL_HONEY) : 0;
    }

    /** Zjada kęs z najbliższego źródła w zasięgu. Fałsz, gdy nic już tam nie ma. */
    static boolean eat(FlyBody fly) {
        Source nearest = near(fly).stream().filter(source -> source.distance(fly) <= REACH)
            .min(Comparator.comparingDouble(source -> source.distance(fly))).orElse(null);
        if (nearest == null) return false;
        if (nearest.item != null) bite(fly, nearest.item);
        else bite(fly.level(), nearest.block);
        fly.report.meal();
        fly.playSound(SoundEvents.GENERIC_EAT, 0.4F, 1.8F);
        MuchaServer.onTouch(fly, "fed", null);
        return true;
    }

    private static void bite(FlyBody fly, ItemEntity item) {
        ItemStack rest = item.getItem().copy();
        if (rest.is(Items.HONEY_BOTTLE)) fly.spawnAtLocation(Items.GLASS_BOTTLE);
        rest.shrink(1);
        if (rest.isEmpty()) item.discard();
        else item.setItem(rest);
    }

    private static void bite(Level level, BlockPos pos) {
        BlockState state = level.getBlockState(pos);
        if (state.is(Blocks.SWEET_BERRY_BUSH)) {
            level.setBlockAndUpdate(pos, state.setValue(SweetBerryBushBlock.AGE, 1));
        } else if (state.is(Blocks.CAKE)) {
            int bites = state.getValue(CakeBlock.BITES);
            if (bites < CakeBlock.MAX_BITES) level.setBlockAndUpdate(pos, state.setValue(CakeBlock.BITES, bites + 1));
            else level.removeBlock(pos, false);
        } else if (honey(state) > 0) {
            level.setBlockAndUpdate(pos, state.setValue(BlockStateProperties.LEVEL_HONEY, honey(state) - 1));
        } else if (CaveVines.hasGlowBerries(state)) {
            level.setBlockAndUpdate(pos, state.setValue(CaveVines.BERRIES, false));
        }
    }
}
