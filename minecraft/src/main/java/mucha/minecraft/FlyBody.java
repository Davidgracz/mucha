package mucha.minecraft;

import java.util.Map;
import java.util.UUID;
import javax.annotation.Nullable;
import net.minecraft.core.BlockPos;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.PathfinderMob;
import net.minecraft.world.entity.ai.attributes.AttributeSupplier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.ai.control.FlyingMoveControl;
import net.minecraft.world.entity.ai.navigation.FlyingPathNavigation;
import net.minecraft.world.entity.ai.navigation.PathNavigation;
import net.minecraft.world.entity.animal.FlyingAnimal;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.pathfinder.PathType;
import net.minecraft.world.level.pathfinder.WalkNodeEvaluator;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/**
 * Ciało Muchy: wykonuje polecenia mózgu i niczego nie wybiera.
 *
 * <p>Nie ma tu celów (goals), losowego latania ani reagowania na graczy. Bez polecenia
 * mucha zostaje tam, gdzie jest. Bez mózgu siada w najbliższym miejscu i zasypia.
 */
public class FlyBody extends PathfinderMob implements FlyingAnimal {
    /** Co mózg kazał zrobić. */
    enum Order { STAY, FLY, LAND, STEER }

    static final double MAX_FLIGHT = 48.0;

    private static final EntityDataAccessor<Boolean> SLEEPING =
        SynchedEntityData.defineId(FlyBody.class, EntityDataSerializers.BOOLEAN);
    /** Tekst w dymku nad Muchą, pusty bez dymka. */
    private static final EntityDataAccessor<String> SPEECH =
        SynchedEntityData.defineId(FlyBody.class, EntityDataSerializers.STRING);
    private static final double ARRIVED = 0.8;
    private static final double DIRECT = 1.5;
    private static final int REPATH_TICKS = 10;
    private static final int MAX_FAILED_PATHS = 5;
    /** Tyle ticków bez zbliżania się do celu oznacza, że nie da się dolecieć. */
    private static final int MAX_STUCK_TICKS = 100;
    private static final int PERCH_RADIUS = 8;
    private static final int PERCH_DEPTH = 48;
    private static final int PERCH_RETRY_TICKS = 40;
    /** Przytrzymany przycisk myszy nie zasypie mózgu dotknięciami. */
    private static final int TOUCH_TICKS = 10;
    /** Tryb neuronów. Bez nowego odczytu przez sekundę mucha przestaje lecieć. */
    private static final int STEERING_TICKS = 20;
    private static final int ESCAPE_TICKS = 12;
    private static final int HOP_TICKS = 12;
    private static final float MAX_TURN = 9.0F;

    /** Nowe ciało nie ma jeszcze mózgu, więc najpierw siada. */
    private Order order = Order.LAND;
    @Nullable private Vec3 target;
    @Nullable private BlockPos perch;
    final FlyReport report = new FlyReport();
    private boolean awake;
    private boolean supervised = true;
    private int failedPaths;
    private int stuckTicks;
    private double closest;
    private int nextPathTick;
    private int nextPerchTick;
    private int speechTicks;
    private int nextTouchTick;
    /** Ostatnie bezpieczne miejsce na wypadek wypadnięcia poza świat. */
    @Nullable private Vec3 lastPerch;
    /** Skąd przyszło ostatnie uderzenie, dopóki mózg się o nim nie dowie. */
    @Nullable private Vec3 hurtFrom;
    /** To samo uderzenie dla oczu, patrz {@link Senses#vision}. */
    @Nullable private Vec3 bumpFrom;
    /** Odległości z poprzedniego spojrzenia, żeby zmierzyć szybkość zbliżania. */
    Map<UUID, Double> distances = Map.of();
    /** Najbliższe słodkie rośliny i bloki; szukanie co sekundę, a nie przy każdym spojrzeniu. */
    @Nullable BlockPos sweetBlock;
    int nextSweetTick;
    /** Poprzednie spojrzenie, do policzenia ruchu obrazu. */
    @Nullable Eyes.Pose lastLook;
    @Nullable private Steering steering;
    private int steeringEnds;
    private int hopEnds;
    private int escapeEnds;
    private int escapeTurn;

    public FlyBody(EntityType<? extends FlyBody> type, Level level) {
        super(type, level);
        moveControl = new Wings(this);
        setNoGravity(true);
        setPersistenceRequired();
        for (PathType danger : new PathType[] {
            PathType.WATER, PathType.LAVA, PathType.DANGER_FIRE, PathType.DAMAGE_FIRE, PathType.DAMAGE_OTHER,
        }) {
            setPathfindingMalus(danger, -1.0F);
        }
    }

    static AttributeSupplier.Builder attributes() {
        return Mob.createMobAttributes()
            .add(Attributes.MAX_HEALTH, 4.0)
            .add(Attributes.FLYING_SPEED, 0.8)
            .add(Attributes.MOVEMENT_SPEED, 0.3)
            .add(Attributes.FOLLOW_RANGE, MAX_FLIGHT);
    }

    // ---- polecenia mózgu ---------------------------------------------------

    /** Leć do punktu. Fałsz, gdy punkt jest niepoprawny albo za daleko. */
    boolean flyTo(Vec3 where) {
        double distance = where.distanceTo(position());
        if (!Double.isFinite(distance) || distance > MAX_FLIGHT || !level().isLoaded(BlockPos.containing(where))) return false;
        begin(Order.FLY);
        target = where;
        closest = distance;
        return true;
    }

    /** Usiądź w najbliższym bezpiecznym miejscu. */
    void land() {
        if (order != Order.LAND) begin(Order.LAND);
    }

    /** Zostań: siedząca siedzi dalej, a lecąca wisi w miejscu. */
    void stay() {
        begin(Order.STAY);
    }

    // ---- lot z neuronów ----------------------------------------------------

    /**
     * Odczyt neuronów ruchu: skręt i ucieczka w prawo dodatnie, wszystko w -1..1.
     *
     * <p>aim: na ile leci prosto do tego, co ma przed oczami; rise: o ile kratek wyżej to jest.
     */
    record Steering(float turn, float speed, float lift, float escape, boolean land, boolean takeoff, float aim, float rise) {
        Steering(float turn, float speed, float lift, float escape, boolean land, boolean takeoff) {
            this(turn, speed, lift, escape, land, takeoff, 0.0F, 0.0F);
        }
    }

    /**
     * Mózg nie podaje celu, tylko skręt, prędkość i siłę lotu. Ciało dba już tylko o to,
     * żeby nie wlecieć w ścianę i nie zgubić się daleko od graczy.
     */
    void steer(Steering next) {
        if (next.escape != 0.0F && tickCount >= escapeEnds) {
            escapeEnds = tickCount + ESCAPE_TICKS;
            // Ostro w bok, a nie dokładnie w tył, tak jak robi to mucha.
            escapeTurn = Math.round(next.escape * 120.0F / ESCAPE_TICKS * 2.0F);
        }
        boolean sitting = onGround() || order == Order.LAND;
        if (sitting && !next.takeoff) {
            if (onGround()) face(next.turn * MAX_TURN); // obraca się na nogach, więc widzi też to, co było za nią
            return;
        }
        if (!sitting && next.land && tickCount >= escapeEnds) {
            land();
            return;
        }
        if (order != Order.STEER) {
            begin(Order.STEER);
            hopEnds = onGround() ? tickCount + HOP_TICKS : tickCount; // podskok tylko z ziemi
        }
        steering = next;
        steeringEnds = tickCount + STEERING_TICKS;
    }

    private void face(float turn) {
        setYRot(getYRot() + turn);
        yBodyRot = yHeadRot = getYRot();
    }

    boolean isFleeing() {
        return tickCount < escapeEnds;
    }

    private void glide() {
        setNoGravity(true);
        if (tickCount > steeringEnds) { // mózg zamilkł
            stay();
            return;
        }
        if (onGround() && tickCount > hopEnds) {
            land();
            return;
        }
        boolean fleeing = isFleeing();
        float turn = fleeing && escapeEnds - tickCount > ESCAPE_TICKS / 2 ? escapeTurn : steering.turn * MAX_TURN;
        Vec3 home = Senses.leash(this);
        if (home != null) turn = Mth.clamp((float) Senses.azimuth(this, home), -MAX_TURN, MAX_TURN);
        Vec3 ahead = Vec3.directionFromRotation(0.0F, getYRot() + turn);
        double speed = fleeing ? 0.4 : 0.05 + 0.15 * steering.speed;
        double height = Senses.altitude(this);
        double wanted = 2.0 + 2.0 * steering.lift + (fleeing ? 1.5 : 0.0);
        double higher = wanted - height;
        if (!fleeing) higher = Mth.lerp(steering.aim, higher, steering.rise);
        double climb = Mth.clamp(higher * 0.1, -0.12, 0.15);
        if (tickCount <= hopEnds) climb = 0.15;
        if (!Senses.clear(this, ahead, 1.0 + speed * 5.0)) {
            if (Senses.clear(this, ahead.add(0.0, 0.8, 0.0).normalize(), 2.0)) {
                climb = 0.18;
                speed *= 0.4;
            } else { // ściana: w bok, gdzie luźniej, a przy remisie tam, gdzie i tak skręca
                boolean right = Senses.clear(this, Vec3.directionFromRotation(0.0F, getYRot() + 60.0F), 2.0);
                boolean left = Senses.clear(this, Vec3.directionFromRotation(0.0F, getYRot() - 60.0F), 2.0);
                turn = (right == left ? turn >= 0.0F : right) ? 2 * MAX_TURN : -2 * MAX_TURN;
                ahead = Vec3.directionFromRotation(0.0F, getYRot() + turn);
                speed *= 0.2;
            }
        }
        face(turn);
        setXRot(0.0F);
        setDeltaMovement(ahead.x * speed, climb, ahead.z * speed);
    }

    /** Skąd przyszedł cios, raz na każde uderzenie. */
    @Nullable Vec3 takeBump() {
        Vec3 from = bumpFrom;
        bumpFrom = null;
        return from;
    }

    private void begin(Order next) {
        order = next;
        steering = null;
        target = null;
        perch = null;
        failedPaths = stuckTicks = 0;
        nextPathTick = nextPerchTick = tickCount;
        halt();
    }

    Order order() {
        return order;
    }

    /** Czy jest w drodze. */
    boolean isBusy() {
        return order == Order.FLY || order == Order.STEER || order == Order.LAND && !onGround();
    }

    // ---- mowa i ból --------------------------------------------------------

    void speak(String text) {
        entityData.set(SPEECH, text);
        speechTicks = 60 + 2 * text.length();
    }

    public String speech() {
        return entityData.get(SPEECH);
    }

    /**
     * Minecraft nadal rozstrzyga, czy cios trafił, i odlicza przerwę między ciosami.
     * Zatrzymujemy dopiero zapis HP, zanim silne trafienie mogłoby wywołać śmierć.
     * Obejmuje to też wczytanie starszego ciała z niepełnym zdrowiem.
     */
    @Override
    public void setHealth(float value) {
        super.setHealth(getMaxHealth());
    }

    /** Kolce krzaka jagód nie szkodzą owadom, w grze tak samo mają pszczoły. */
    @Override
    public boolean isInvulnerableTo(DamageSource source) {
        return source.is(DamageTypes.SWEET_BERRY_BUSH) || super.isInvulnerableTo(source);
    }

    @Override
    public void makeStuckInBlock(BlockState state, Vec3 slowdown) {
        if (!state.is(Blocks.SWEET_BERRY_BUSH)) super.makeStuckInBlock(state, slowdown);
    }

    @Override
    public boolean hurt(DamageSource source, float amount) {
        boolean hurt = super.hurt(source, amount);
        if (hurt && amount > 0.0F && !level().isClientSide) {
            Entity attacker = source.getEntity();
            hurtFrom = bumpFrom = attacker != null ? attacker.position() : position();
            if (isAlive()) MuchaServer.onTouch(this, "hit", attacker instanceof Player player ? player : null);
            MuchaServer.onHurt(this);
        }
        return hurt;
    }

    @Override
    public void die(DamageSource source) {
        // Także bezpośrednie die() nie tworzy drugiego ciała. Przywołanie nadal używa discard().
    }

    @Override
    protected void onBelowWorld() {
        super.onBelowWorld();
        if (level().isClientSide || !isAlive()) return;
        // Po spadnięciu w pustkę ta sama Mucha wraca nad mapę, bez pętli obrażeń.
        Vec3 safe = lastPerch;
        if (safe == null || !level().isLoaded(BlockPos.containing(safe))) {
            int y = level().getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING,
                getBlockX(), getBlockZ());
            safe = new Vec3(getX(), Math.max(y, level().getMinBuildHeight()) + 2.0, getZ());
        }
        stay();
        setNoGravity(true);
        setDeltaMovement(Vec3.ZERO);
        setPos(safe.x, safe.y + 0.5, safe.z);
    }

    /** Podanie czegoś słodkiego albo głaskanie pustą ręką. Czy zje, wybiera mózg. */
    @Override
    protected InteractionResult mobInteract(Player player, InteractionHand hand) {
        ItemStack item = player.getItemInHand(hand);
        boolean offer = Senses.sweet(item) || Senses.bitter(item);
        if (!offer && (!item.isEmpty() || hand != InteractionHand.MAIN_HAND)) return super.mobInteract(player, hand);
        if (level().isClientSide) return InteractionResult.SUCCESS;
        if (!awake || tickCount < nextTouchTick) return InteractionResult.CONSUME;
        nextTouchTick = tickCount + TOUCH_TICKS;
        MuchaServer.onTouch(this, !offer ? "pet" : Senses.bitter(item) ? "offer_bitter" : "offer", player);
        return InteractionResult.CONSUME;
    }

    /** Miejsce napastnika (albo własne, np. przy ogniu). Każde uderzenie zgłaszane jest raz. */
    @Nullable Vec3 takeHurt() {
        Vec3 from = hurtFrom;
        hurtFrom = null;
        return from;
    }

    // ---- sen ---------------------------------------------------------------

    /** Czy mózg jest połączony. Obudzona mucha czeka na polecenie, nie wraca do starego. */
    void setAwake(boolean value) {
        if (awake == value) return;
        awake = value;
        if (awake) stay();
        else land();
    }

    boolean isAwake() {
        return awake;
    }

    public boolean isAsleep() {
        return entityData.get(SLEEPING);
    }

    /** Tylko do testów: ciało bez nadzoru serwera, sterowane ręcznie. */
    void release() {
        supervised = false;
    }

    // ---- ruch --------------------------------------------------------------

    @Override
    public void tick() {
        if (!level().isClientSide && supervised && !MuchaServer.supervise(this)) {
            discard();
            return;
        }
        super.tick();
    }

    @Override
    protected void customServerAiStep() {
        super.customServerAiStep();
        if (onGround() && !isInLava() && !isInWater() && !isOnFire()) lastPerch = position();
        if (speechTicks > 0 && --speechTicks == 0) entityData.set(SPEECH, "");
        if (isInWater() || isInLava()) {
            Vec3 motion = getDeltaMovement();
            setDeltaMovement(motion.x, 0.15, motion.z);
        }
        switch (order) {
            case FLY -> fly();
            case LAND -> descend();
            case STAY -> setNoGravity(!onGround());
            case STEER -> glide();
        }
        boolean resting = order == Order.LAND && (onGround() || perch == null);
        entityData.set(SLEEPING, !awake && resting);
    }

    private void fly() {
        setNoGravity(true);
        double distance = target.distanceTo(position());
        if (distance < ARRIVED) {
            stay();
            return;
        }
        if (distance < closest - 0.1) {
            closest = distance;
            stuckTicks = 0;
        } else if (++stuckTicks > MAX_STUCK_TICKS) {
            stay();
            return;
        }
        if (!navigate(target)) stay();
    }

    private void descend() {
        if (onGround()) {
            halt();
            setNoGravity(false);
            return;
        }
        if (perch == null || !canPerch(perch)) {
            perch = null;
            if (tickCount >= nextPerchTick) {
                nextPerchTick = tickCount + PERCH_RETRY_TICKS;
                failedPaths = 0;
                perch = findPerch();
            }
        }
        if (perch == null) { // np. nad pustką: nie ma gdzie usiąść
            halt();
            setNoGravity(true);
            return;
        }
        Vec3 above = Vec3.atBottomCenterOf(perch);
        double dx = above.x - getX();
        double dz = above.z - getZ();
        boolean overPerch = dx * dx + dz * dz < 0.3 * 0.3 && getY() >= perch.getY() - 0.5;
        if (overPerch) { // miękkie opadanie, patrz aiStep
            halt();
            setNoGravity(false);
        } else {
            setNoGravity(true);
            if (!navigate(perch.getY() < getY() - 1.0 && dx * dx + dz * dz > 1.0 ? above.add(0, 0.5, 0) : above)) perch = null;
        }
    }

    /** Przerywa lot od razu, bez dokańczania ostatniego ruchu. */
    private void halt() {
        getNavigation().stop();
        ((Wings) moveControl).halt();
    }

    /** Fałsz, gdy kilka razy z rzędu nie udało się znaleźć drogi. */
    private boolean navigate(Vec3 where) {
        // Szukanie drogi działa z dokładnością do bloku, więc końcówkę mucha leci prosto.
        if (where.distanceTo(position()) < DIRECT && clearWay(where)) {
            getNavigation().stop();
            getMoveControl().setWantedPosition(where.x, where.y, where.z, 1.0);
            return true;
        }
        if (tickCount < nextPathTick) return true;
        nextPathTick = tickCount + REPATH_TICKS;
        if (!getNavigation().isDone()) return true;
        if (getNavigation().moveTo(where.x, where.y, where.z, 1.0)) {
            failedPaths = 0;
            return true;
        }
        return ++failedPaths < MAX_FAILED_PATHS;
    }

    private boolean clearWay(Vec3 where) {
        Vec3 middle = new Vec3(0.0, getBbHeight() / 2.0, 0.0);
        return level().clip(new ClipContext(
            position().add(middle), where.add(middle), ClipContext.Block.COLLIDER, ClipContext.Fluid.ANY, this
        )).getType() == HitResult.Type.MISS;
    }

    /** Najbliższe miejsce pod muchą, na którym da się usiąść. Zawsze ta sama kolejność, bez losowania. */
    @Nullable private BlockPos findPerch() {
        BlockPos here = blockPosition();
        BlockPos best = null;
        double bestDistance = Double.MAX_VALUE;
        for (int dx = -PERCH_RADIUS; dx <= PERCH_RADIUS; dx++) {
            for (int dz = -PERCH_RADIUS; dz <= PERCH_RADIUS; dz++) {
                BlockPos column = here.offset(dx, 0, dz);
                if (!level().isLoaded(column)) continue;
                BlockPos found = firstPerchBelow(column);
                if (found == null) continue;
                double distance = found.distToCenterSqr(position());
                // Miejsce prosto pod muchą wygrywa: nie wymaga szukania drogi.
                if (dx == 0 && dz == 0) return found;
                if (distance < bestDistance) {
                    best = found;
                    bestDistance = distance;
                }
            }
        }
        return best;
    }

    @Nullable private BlockPos firstPerchBelow(BlockPos top) {
        int lowest = Math.max(level().getMinBuildHeight(), top.getY() - PERCH_DEPTH);
        for (BlockPos pos = top; pos.getY() >= lowest; pos = pos.below()) {
            if (canPerch(pos)) return pos;
            if (WalkNodeEvaluator.getPathTypeStatic(this, pos) != PathType.OPEN) return null;
        }
        return null;
    }

    private boolean canPerch(BlockPos pos) {
        PathType type = WalkNodeEvaluator.getPathTypeStatic(this, pos);
        return type == PathType.WALKABLE || type == PathType.WATER_BORDER;
    }

    @Override
    public void aiStep() {
        super.aiStep();
        Vec3 motion = getDeltaMovement();
        if (!onGround() && !isNoGravity() && motion.y < 0.0) setDeltaMovement(motion.multiply(1.0, 0.6, 1.0));
    }

    @Override
    protected PathNavigation createNavigation(Level level) {
        FlyingPathNavigation navigation = new FlyingPathNavigation(this, level);
        navigation.setCanOpenDoors(false);
        navigation.setCanFloat(false);
        navigation.setCanPassDoors(true);
        return navigation;
    }

    @Override
    protected float getFlyingSpeed() {
        return 0.04F;
    }

    @Override
    public boolean isFlying() {
        return !onGround();
    }

    // ---- drobiazgi ---------------------------------------------------------

    @Override
    protected void defineSynchedData(SynchedEntityData.Builder builder) {
        super.defineSynchedData(builder);
        builder.define(SLEEPING, false);
        builder.define(SPEECH, "");
    }

    @Override
    public boolean removeWhenFarAway(double distance) {
        return false;
    }

    @Override
    protected void checkFallDamage(double y, boolean onGround, BlockState state, BlockPos pos) {}

    @Override
    protected void playStepSound(BlockPos pos, BlockState state) {}

    private static final class Wings extends FlyingMoveControl {
        private Wings(Mob mob) {
            super(mob, 20, true);
        }

        private void halt() {
            operation = Operation.WAIT;
        }
    }
}
