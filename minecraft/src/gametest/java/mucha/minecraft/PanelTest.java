package mucha.minecraft;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.util.concurrent.atomic.AtomicLong;

/** Sprawdza panel bez logowania do gry i bez połączenia z botem. */
public final class PanelTest {
    private PanelTest() {}

    public static void verify() {
        AtomicLong clock = new AtomicLong();
        FlyReport report = new FlyReport(clock::get);
        JsonObject vision = JsonParser.parseString("""
            {"image":"klatka","objects":[
              {"kind":"player","id":"ukryty","distance":5.5,"food":true,"azimuth":-40},
              {"kind":"player","id":"drugi","distance":2,"food":false,"azimuth":0},
              {"kind":"monster","distance":4.3,"azimuth":90}],"fire":3}
            """).getAsJsonObject();
        report.observe(vision);
        report.hit();
        JsonObject steer = JsonParser.parseString("""
            {"appetite":0.83,"sugar":0.24,"activity":0.07,"alarm":1.8,"hit_signal":true}
            """).getAsJsonObject();
        report.brain(steer);
        JsonObject s = report.sample(true, true, true, false);
        check(s.get("action").getAsString().equals("Ucieka") && s.get("signal").getAsBoolean());
        check(s.get("alarm").getAsInt() == 100 && s.get("appetite").getAsInt() == 83);
        check(s.get("sugar").getAsInt() == 24 && s.get("activity").getAsInt() == 7);
        check(s.get("player").getAsInt() == 20 && s.get("food").getAsInt() == 55);
        check(s.get("foodAngle").getAsInt() == -40 && s.get("monsterAngle").getAsInt() == 90);
        check(s.get("fire").getAsInt() == 30 && !s.has("objects") && !s.toString().contains("ukryty"));
        check(!report.sample(false, false, false, true).has("image"));
        check(!report.sample(false, false, false, true).has("signal"));
        report.meal();
        clock.set(1_000_000_000L);
        s = report.sample(true, false, false, false);
        check(s.get("action").getAsString().equals("Je") && !s.get("signal").getAsBoolean());
        check(s.get("hitAge").getAsInt() == 1);
        clock.set(2_000_000_000L);
        s = report.sample(true, false, false, false);
        check(!s.has("image") && !s.has("appetite") && s.get("action").getAsString().equals("Siedzi"));
        report.brain(new JsonObject());
        check(!report.sample(true, true, false, false).has("sugar"));
    }

    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("Błędny odczyt panelu Muchy");
    }
}
