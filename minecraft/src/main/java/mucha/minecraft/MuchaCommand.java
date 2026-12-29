package mucha.minecraft;

import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.coordinates.Vec3Argument;
import net.minecraft.network.chat.Component;
import net.neoforged.neoforge.event.RegisterCommandsEvent;

/** Komendy /mucha. */
final class MuchaCommand {
    private static final SimpleCommandExceptionType NO_BODY = new SimpleCommandExceptionType(
        Component.literal("Muchy nie ma w pobliżu graczy. Użyj /mucha przywolaj"));
    private static final SimpleCommandExceptionType NO_BRAIN = new SimpleCommandExceptionType(
        Component.translatable("mucha.spi"));
    private static final SimpleCommandExceptionType NOT_MANUAL = new SimpleCommandExceptionType(
        Component.literal("Muchą steruje jej mózg. Do prób włącz /mucha recznie tak"));
    private static final SimpleCommandExceptionType TOO_FAR = new SimpleCommandExceptionType(
        Component.literal("Za daleko, najwyżej " + (int) FlyBody.MAX_FLIGHT + " bloków"));

    private MuchaCommand() {}

    static void register(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("mucha")
            .then(Commands.literal("polacz").executes(MuchaCommand::link))
            .then(admin("panel").executes(context -> {
                FlyPanel.open(context.getSource().getPlayerOrException());
                return 1;
            }))
            .then(admin("status").executes(MuchaCommand::status))
            .then(admin("przywolaj").executes(context -> {
                CommandSourceStack source = context.getSource();
                MuchaServer.summon(source.getLevel(), source.getPosition().add(0.0, 1.5, 0.0));
                return say(context, "Mucha jest tutaj");
            }))
            .then(admin("recznie")
                .then(Commands.literal("tak").executes(context -> {
                    MuchaServer.setManual(true);
                    return say(context, "Sterowanie ręczne: mózg Muchy jest pomijany do /mucha recznie nie");
                }))
                .then(Commands.literal("nie").executes(context -> {
                    MuchaServer.setManual(false);
                    return say(context, "Muchą znów steruje jej mózg");
                })))
            .then(admin("lec").then(Commands.argument("cel", Vec3Argument.vec3()).executes(context -> {
                if (!controlled(context).flyTo(Vec3Argument.getVec3(context, "cel"))) throw TOO_FAR.create();
                return say(context, "Mucha leci");
            })))
            .then(admin("siadz").executes(context -> {
                controlled(context).land();
                return say(context, "Mucha siada");
            }))
            .then(admin("zostan").executes(context -> {
                controlled(context).stay();
                return say(context, "Mucha zostaje");
            })));
    }

    /** Wszystko poza łączeniem konta jest dla administratora. */
    private static LiteralArgumentBuilder<CommandSourceStack> admin(String name) {
        return Commands.literal(name).requires(source -> source.hasPermission(2));
    }

    private static int link(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        if (!MuchaServer.askForCode(context.getSource().getPlayerOrException())) throw NO_BRAIN.create();
        return 1;
    }

    private static FlyBody controlled(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        if (!MuchaServer.manual()) throw NOT_MANUAL.create();
        FlyBody fly = MuchaServer.body(context.getSource().getServer());
        if (fly == null) throw NO_BODY.create();
        fly.setAwake(true);
        return fly;
    }

    private static int status(CommandContext<CommandSourceStack> context) {
        FlyBody fly = MuchaServer.body(context.getSource().getServer());
        String brain = MuchaServer.manual() ? "sterowanie ręczne" : MuchaServer.connected() ? "połączony" : "brak połączenia";
        String body = fly == null
            ? (MuchaServer.data(context.getSource().getServer()).waiting() ? "zginęła, zaraz się odrodzi" : "brak albo w niewczytanym miejscu")
            : (fly.isAsleep() ? "śpi" : fly.onGround() ? "siedzi" : "lata") + " w " + fly.blockPosition().toShortString();
        return say(context, "Mózg: " + brain + ". Ciało: " + body);
    }

    private static int say(CommandContext<CommandSourceStack> context, String text) {
        context.getSource().sendSuccess(() -> Component.literal(text), false);
        return 1;
    }
}
