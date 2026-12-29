package mucha.minecraft.client;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.util.Arrays;
import java.util.Base64;
import mucha.minecraft.FlyPanel;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;
import net.neoforged.neoforge.network.PacketDistributor;

/** Obraz i zmysły od serwera. Panel nie zatrzymuje świata ani nie steruje Muchą. */
public final class FlyScreen extends Screen {
    private static final int W = 396, H = 238;
    private static final int INK = 0xff101821, BLOCK = 0xff192633, LINE = 0xff304352;
    private static final int TEXT = 0xfff0f7ff, MUTED = 0xffa3b8c8, MINT = 0xff63e6bc;
    private static final int GOLD = 0xffffce62, RED = 0xffff806f, BLUE = 0xff75c9ff;
    private final int[] history = new int[67];
    private JsonObject data = new JsonObject();
    private byte[] image = new byte[0];
    private boolean motion;
    private int age, ticks;

    private FlyScreen() {
        super(Component.literal("Panel Muchy"));
        Arrays.fill(history, -1);
    }

    static void receive(FlyPanel.Frame packet) {
        Minecraft game = Minecraft.getInstance();
        if (game.player == null || game.level == null) return;
        if (packet.open() && !(game.screen instanceof FlyScreen)) game.setScreen(new FlyScreen());
        if (game.screen instanceof FlyScreen screen) screen.update(packet.data());
    }

    private void update(String json) {
        data = JsonParser.parseString(json).getAsJsonObject();
        age = 0;
        image = data.has("image") ? Base64.getDecoder().decode(data.get("image").getAsString()) : new byte[0];
        System.arraycopy(history, 1, history, 0, history.length - 1);
        history[history.length - 1] = num("alarm");
    }

    @Override public boolean isPauseScreen() { return false; }

    @Override public void tick() {
        if (minecraft.getConnection() == null || minecraft.player == null) return;
        if (++ticks % 20 == 0) PacketDistributor.sendToServer(new FlyPanel.Watch(true));
        if (++age == 45) {
            data = new JsonObject();
            image = new byte[0];
            Arrays.fill(history, -1);
        }
    }

    @Override public void removed() {
        if (minecraft.getConnection() != null && minecraft.player != null && minecraft.level != null)
            PacketDistributor.sendToServer(new FlyPanel.Watch(false));
    }

    @Override public boolean keyPressed(int key, int scan, int mods) {
        if (key == 32) { motion = !motion; return true; }
        return super.keyPressed(key, scan, mods);
    }

    private int num(String key) { return data.has(key) ? data.get(key).getAsInt() : -1; }

    private String label(String key, String fallback) {
        return data.has(key) ? data.get(key).getAsString() : fallback;
    }

    private static String decimal(int n) { return n / 10 + "," + n % 10; }

    private void text(GuiGraphics g, int x, int y, String s, int color) {
        g.drawString(font, s, x, y, color, false);
    }

    private void right(GuiGraphics g, int x, int y, String s, int color) {
        text(g, x - font.width(s), y, s, color);
    }

    @Override public void render(GuiGraphics g, int mouseX, int mouseY, float delta) {
        g.fill(0, 0, width, height, 0x9004090f);
        float zoom = Math.min(1.5F, Math.min((width - 8F) / W, (height - 8F) / H));
        if (zoom >= 1 && zoom < 1.5F) zoom = 1;
        g.pose().pushPose();
        g.pose().translate(Math.round((width - W * zoom) / 2), Math.round((height - H * zoom) / 2), 0);
        g.pose().scale(zoom, zoom, 1);
        g.fill(-1, -1, W + 1, H + 1, LINE);
        g.fill(0, 0, W, H, INK);
        g.fill(0, 0, W, 2, MINT);
        // Pikselowa mucha
        g.fill(12, 12, 17, 18, BLUE);
        g.fill(22, 12, 27, 18, BLUE);
        g.fill(17, 10, 22, 21, MINT);
        g.fill(16, 9, 23, 12, TEXT);
        text(g, 35, 12, "MUCHA", MINT);
        text(g, 82, 12, label("action", "Brak danych"), TEXT);
        text(g, 175, 12, "Aktywność sieci", MUTED);
        right(g, 288, 12, percent(num("activity")), BLUE);
        right(g, 383, 12, label("mode", "Brak łącza"), data.has("appetite") ? MINT : GOLD);
        g.fill(9, 30, 240, 212, BLOCK);
        g.fill(246, 30, 387, 212, BLOCK);
        text(g, 17, 39, "OCZY MUCHY", TEXT);
        right(g, 232, 39, motion ? "Ruch" : "Jasność", BLUE);
        eyes(g);
        target(g, 149, "player", "Gracz", BLUE);
        target(g, 164, "food", "Słodkie w dłoni", GOLD);
        target(g, 179, "monster", "Potwór", RED);
        target(g, 194, "fire", "Ogień", 0xffff9955);
        int hp = num("hp"), max = num("max");
        gauge(g, 39, "Zdrowie", max > 0 ? 100 * hp / max : -1,
            max > 0 ? decimal(hp) + " / " + decimal(max) : "-", MINT);
        int hunger = num("appetite");
        gauge(g, 64, hunger < 0 ? "Apetyt" : hunger >= 65 ? "Głodna" : hunger <= 30 ? "Syta" : "Apetyt",
            hunger, percent(hunger), GOLD);
        gauge(g, 89, "Cukier", num("sugar"), percent(num("sugar")), BLUE);
        g.fill(254, 113, 379, 114, LINE);
        boolean pain = data.has("signal") && data.get("signal").getAsBoolean();
        text(g, 254, 121, "Sygnał bólu", TEXT);
        right(g, 379, 121, !data.has("signal") ? "-" : pain ? "TAK" : "NIE", pain ? RED : MUTED);
        text(g, 254, 136, "Trafienie", MUTED);
        int t = num("hitAge");
        right(g, 379, 136, t < 0 ? "-" : t == 0 ? "teraz" : t < 60 ? t + " s temu"
            : t < 3600 ? t / 60 + " min temu" : t / 3600 + " h temu", t >= 0 && t < 3 ? RED : TEXT);
        text(g, 254, 158, "Próg ucieczki", TEXT);
        right(g, 379, 158, percent(num("alarm")), GOLD);
        g.fill(250, 172, 384, 204, INK);
        for (int i = 0; i < history.length; i++) {
            int v = history[i];
            if (v >= 0) g.fill(250 + i * 2, 203 - v * 30 / 100, 252 + i * 2, 204,
                v >= 100 ? RED : MINT);
        }
        text(g, 12, 221, "[Spacja]  " + (motion ? "Pokaż jasność" : "Pokaż ruch"), MUTED);
        right(g, 383, 221, "[Esc]  Zamknij", MUTED);
        g.pose().popPose();
    }

    private static String percent(int v) { return v < 0 ? "-" : v + "%"; }

    private void gauge(GuiGraphics g, int y, String name, int v, String value, int color) {
        text(g, 254, y, name, TEXT);
        right(g, 379, y, value, v < 0 ? MUTED : color);
        g.fill(254, y + 12, 379, y + 17, INK);
        if (v > 0) g.fill(254, y + 12, 254 + Math.min(v, 100) * 125 / 100, y + 17, color);
    }

    private void eyes(GuiGraphics g) {
        g.fill(16, 54, 233, 137, INK);
        if (image.length != 648) {
            text(g, 30, 92, "Brak obrazu z oczu", MUTED);
            return;
        }
        for (int i = 0; i < 216; i++) {
            int x = 17 + (i % 24) * 9, y = 55 + (8 - i / 24) * 9;
            int b = image[i] & 255;
            int color = 0xff000000 | b * 0x010101;
            if (motion) {
                int dx = image[216 + i], dy = image[432 + i];
                int v = Math.min(225, (int) (Math.hypot(dx, dy) * 6));
                color = 0xff101820 + (dx >= 0 ? v * 0x000100 + v * 9 / 10 : v * 0x010000 + (v / 2) * 256);
            }
            g.fill(x, y, x + 8, y + 8, color);
        }
        text(g, 17, 138, "lewo", MUTED);
        text(g, 117, 138, "przód", MUTED);
        right(g, 232, 138, "prawo", MUTED);
        g.fill(126, 52, 131, 56, MINT);
    }

    private void target(GuiGraphics g, int y, String key, String title, int color) {
        int d = num(key);
        g.fill(17, y + 1, 21, y + 6, d < 0 ? LINE : color);
        text(g, 27, y, title, d < 0 ? MUTED : TEXT);
        String where = "";
        if (data.has(key + "Angle")) {
            int a = num(key + "Angle");
            where = Math.abs(a) > 150 ? "tył" : Math.abs(a) < 20 ? "przód" : a < 0 ? "lewo" : "prawo";
            if (image.length == 648) {
                int x = 21 + Math.floorMod(Math.round(a / 15F) + 12, 24) * 9;
                g.fill(x - 3, 131, x + 3, 136, INK);
                g.fill(x - 2, 132, x + 2, 135, color);
            }
        }
        right(g, 232, y, d < 0 ? "-" : where + "   " + decimal(d) + " bl.", d < 0 ? MUTED : color);
    }
}
