package mucha.minecraft;

import net.neoforged.neoforge.common.ModConfigSpec;

/** Plik config/mucha-common.toml. Zmienne środowiskowe mają pierwszeństwo. */
final class MuchaConfig {
    static final String TOKEN_ENV = "MUCHA_MINECRAFT_TOKEN";
    static final String PORT_ENV = "MUCHA_MINECRAFT_PORT";
    static final ModConfigSpec SPEC;

    private static final ModConfigSpec.IntValue PORT;
    private static final ModConfigSpec.ConfigValue<String> TOKEN;

    static {
        ModConfigSpec.Builder builder = new ModConfigSpec.Builder();
        builder.push("most");
        PORT = builder.comment("Port mostu Muchy na tej samej maszynie ([minecraft] port w config.toml Muchy).")
            .defineInRange("port", 8766, 1, 65535);
        TOKEN = builder.comment(
                "Ten sam token co " + TOKEN_ENV + " w .env Muchy. Pusty: Mucha śpi.",
                "Bezpieczniej podać go w zmiennej środowiskowej " + TOKEN_ENV + ".")
            .define("token", "");
        builder.pop();
        SPEC = builder.build();
    }

    private MuchaConfig() {}

    static String token() {
        String env = System.getenv(TOKEN_ENV);
        return (env != null && !env.isBlank() ? env : TOKEN.get()).strip();
    }

    static int port() {
        String env = System.getenv(PORT_ENV);
        if (env != null && !env.isBlank()) {
            try {
                int port = Integer.parseInt(env.strip());
                if (port > 0 && port <= 65535) return port;
            } catch (NumberFormatException ignored) {
                // niżej: ostrzeżenie i wartość z pliku
            }
            Mucha.LOG.warn("{} nie jest numerem portu, używam {}", PORT_ENV, PORT.get());
        }
        return PORT.get();
    }
}
