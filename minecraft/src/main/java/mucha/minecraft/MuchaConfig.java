package mucha.minecraft;

import net.neoforged.neoforge.common.ModConfigSpec;

/** Plik config/mucha-common.toml. Zmienne środowiskowe mają pierwszeństwo. */
final class MuchaConfig {
    static final String TOKEN_ENV = "MUCHA_MINECRAFT_TOKEN";
    static final String PORT_ENV = "MUCHA_MINECRAFT_PORT";
    static final String ADDRESS_ENV = "MUCHA_MINECRAFT_ADDRESS";
    static final String CERTIFICATE_ENV = "MUCHA_MINECRAFT_CERTIFICATE";
    static final ModConfigSpec SPEC;

    private static final ModConfigSpec.ConfigValue<String> ADDRESS;
    private static final ModConfigSpec.IntValue PORT;
    private static final ModConfigSpec.ConfigValue<String> CERTIFICATE;
    private static final ModConfigSpec.ConfigValue<String> TOKEN;

    static {
        ModConfigSpec.Builder builder = new ModConfigSpec.Builder();
        builder.push("most");
        ADDRESS = builder.comment("Adres maszyny, na której działa Mucha. 127.0.0.1: ta sama co serwer gry.")
            .define("address", BridgeClient.LOCAL);
        PORT = builder.comment(
                "Port mostu z config.toml Muchy, sekcja [minecraft]:",
                "port na tej samej maszynie, public_port na innej.")
            .defineInRange("port", 8766, 1, 65535);
        CERTIFICATE = builder.comment(
                "Odcisk SHA-256 certyfikatu Muchy (wypisuje go przy starcie). Włącza szyfrowanie.",
                "Na innej maszynie wymagany: bez niego mod się nie połączy, żeby nie wysłać tokena otwarcie.")
            .define("certificate", "");
        TOKEN = builder.comment(
                "Ten sam token co " + TOKEN_ENV + " w .env Muchy. Pusty: Mucha śpi.",
                "Bezpieczniej podać go w zmiennej środowiskowej " + TOKEN_ENV + ".")
            .define("token", "");
        builder.pop();
        SPEC = builder.build();
    }

    private MuchaConfig() {}

    static String token() {
        return text(TOKEN_ENV, TOKEN);
    }

    static String address() {
        return text(ADDRESS_ENV, ADDRESS);
    }

    static String certificate() {
        return text(CERTIFICATE_ENV, CERTIFICATE);
    }

    private static String text(String name, ModConfigSpec.ConfigValue<String> value) {
        String env = System.getenv(name);
        return (env != null && !env.isBlank() ? env : value.get()).strip();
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
