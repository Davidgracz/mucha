package mucha.minecraft;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.util.function.LongSupplier;

/** Ostatnie próbki jednego ciała. Zegar monotoniczny działa również przy niskim TPS. */
final class FlyReport {
    private final LongSupplier clock;
    private JsonObject vision;
    private long seen, read, hit, fed, signal;
    private boolean wasHit, ate, felt, telemetry;
    private double appetite, sugar, alarm, activity;
    private boolean land, takeoff;

    FlyReport() { this(System::nanoTime); }
    FlyReport(LongSupplier clock) { this.clock = clock; }

    void observe(JsonObject frame) {
        vision = frame;
        seen = clock.getAsLong();
    }

    void hit() { wasHit = true; hit = clock.getAsLong(); }
    void meal() { ate = true; fed = clock.getAsLong(); }

    void brain(JsonObject steer) {
        read = clock.getAsLong();
        appetite = value(steer, "appetite");
        sugar = value(steer, "sugar");
        activity = value(steer, "activity");
        alarm = value(steer, "alarm");
        telemetry = Double.isFinite(appetite) && Double.isFinite(sugar) && Double.isFinite(alarm);
        if (telemetry && steer.has("hit_signal") && steer.get("hit_signal").isJsonPrimitive()
            && steer.get("hit_signal").getAsBoolean()) {
            signal = read;
            felt = true;
        }
        land = steer.has("land") && steer.get("land").isJsonPrimitive() && steer.get("land").getAsBoolean();
        takeoff = steer.has("takeoff") && steer.get("takeoff").isJsonPrimitive() && steer.get("takeoff").getAsBoolean();
    }

    private static double value(JsonObject message, String name) {
        JsonElement element = message.get(name);
        return element != null && element.isJsonPrimitive() && element.getAsJsonPrimitive().isNumber()
            ? element.getAsDouble() : Double.NaN;
    }

    JsonObject sample(boolean live, boolean air, boolean fleeing, boolean asleep) {
        long now = clock.getAsLong();
        JsonObject out = new JsonObject();
        boolean brain = live && telemetry && now - read < 2_000_000_000L;
        String action = asleep ? "Śpi" : fleeing ? "Ucieka" : ate && now - fed < 1_500_000_000L ? "Je"
            : air ? (brain && land ? "Ląduje" : "Leci") : (brain && takeoff ? "Startuje" : "Siedzi");
        out.addProperty("action", action);
        if (wasHit) out.addProperty("hitAge", (now - hit) / 1_000_000_000L);
        if (brain) {
            out.addProperty("appetite", percent(appetite));
            out.addProperty("sugar", percent(sugar));
            if (Double.isFinite(activity)) out.addProperty("activity", percent(activity));
            out.addProperty("alarm", percent(alarm));
            out.addProperty("signal", felt && now - signal < 1_000_000_000L);
        }
        if (live && vision != null && now - seen < 2_000_000_000L) {
            // Bez identyfikatorów, nazw graczy i drugiego pomiaru obrazu.
            out.addProperty("image", vision.get("image").getAsString());
            for (JsonElement element : vision.getAsJsonArray("objects")) {
                JsonObject obj = element.getAsJsonObject();
                String kind = obj.get("kind").getAsString();
                if (!kind.equals("food")) closest(out, obj, kind.equals("monster") ? "monster" : "player");
                if (obj.has("food") && obj.get("food").getAsBoolean()) closest(out, obj, "food");
            }
            if (vision.has("fire")) out.addProperty("fire", Math.round(value(vision, "fire") * 10));
        }
        return out;
    }

    private static int percent(double x) { return (int) Math.round(Math.clamp(x, 0.0, 1.0) * 100); }

    private static void closest(JsonObject out, JsonObject obj, String key) {
        long distance = Math.round(value(obj, "distance") * 10);
        if (!out.has(key) || out.get(key).getAsLong() > distance) {
            out.addProperty(key, distance);
            out.addProperty(key + "Angle", Math.round(value(obj, "azimuth")));
        }
    }
}
