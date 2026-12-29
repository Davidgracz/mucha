package mucha.minecraft.client;

import com.mojang.blaze3d.vertex.PoseStack;
import java.util.List;
import mucha.minecraft.FlyBody;
import mucha.minecraft.Mucha;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.MobRenderer;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.FormattedText;
import net.minecraft.network.chat.Style;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EntityAttachment;
import net.minecraft.world.phys.Vec3;

final class FlyRenderer extends MobRenderer<FlyBody, FlyModel> {
    private static final float SCALE = 0.6F;
    private static final int BUBBLE_WIDTH = 160;
    private static final float LINE_HEIGHT = 0.26F;
    private static final float TEXT_SCALE = 0.025F; // jak podpisy w grze
    /** Mucha jest mała, więc dymek wisi niżej niż zwykły podpis. */
    private static final float BUBBLE_DROP = 0.2F;
    private static final double BUBBLE_DISTANCE = 32.0;
    private static final ResourceLocation AWAKE = texture("mucha");
    private static final ResourceLocation ASLEEP = texture("mucha_spi");

    FlyRenderer(EntityRendererProvider.Context context) {
        super(context, new FlyModel(context.bakeLayer(FlyModel.LAYER)), 0.2F);
    }

    private static ResourceLocation texture(String name) {
        return ResourceLocation.fromNamespaceAndPath(Mucha.ID, "textures/entity/" + name + ".png");
    }

    @Override
    public ResourceLocation getTextureLocation(FlyBody fly) {
        return fly.isAsleep() ? ASLEEP : AWAKE;
    }

    @Override
    protected boolean shouldShowName(FlyBody fly) {
        if (fly.speech().isEmpty()) return super.shouldShowName(fly);
        return Minecraft.renderNames() && entityRenderDispatcher.distanceToSqr(fly) < BUBBLE_DISTANCE * BUBBLE_DISTANCE;
    }

    /** Gdy Mucha mówi, zamiast imienia jest nad nią to, co powiedziała. */
    @Override
    protected void renderNameTag(FlyBody fly, Component name, PoseStack pose, MultiBufferSource buffer, int light, float partialTick) {
        if (fly.speech().isEmpty()) {
            super.renderNameTag(fly, name, pose, buffer, light, partialTick);
            return;
        }
        List<FormattedText> lines = getFont().getSplitter().splitLines(fly.speech(), BUBBLE_WIDTH, Style.EMPTY);
        for (int i = 0; i < lines.size(); i++) {
            pose.pushPose();
            pose.translate(0.0F, LINE_HEIGHT * (lines.size() - 1 - i) - BUBBLE_DROP, 0.0F);
            renderLine(fly, lines.get(i).getString(), pose, buffer, light, partialTick);
            pose.popPose();
        }
    }

    /**
     * Jak zwykły podpis, ale litery są tuż przed tłem. Podpis z gry rysuje je na tej samej głębokości,
     * a shadery robią z tła nieprzezroczysty pasek, który je zasłania.
     */
    private void renderLine(FlyBody fly, String line, PoseStack pose, MultiBufferSource buffer, int light, float partialTick) {
        Vec3 at = fly.getAttachments().getNullable(EntityAttachment.NAME_TAG, 0, fly.getViewYRot(partialTick));
        if (at == null) return;
        Font font = getFont();
        float x = -font.width(line) / 2.0F;
        int background = (int) (Minecraft.getInstance().options.getBackgroundOpacity(0.25F) * 255.0F) << 24;
        pose.pushPose();
        pose.translate(at.x, at.y + 0.5, at.z);
        pose.mulPose(entityRenderDispatcher.cameraOrientation());
        pose.scale(TEXT_SCALE, -TEXT_SCALE, TEXT_SCALE);
        font.drawInBatch(line, x, 0, 0x20FFFFFF, false, pose.last().pose(), buffer, Font.DisplayMode.NORMAL, background, light);
        pose.translate(0.0F, 0.0F, 1.0F);
        font.drawInBatch(line, x, 0, -1, false, pose.last().pose(), buffer, Font.DisplayMode.NORMAL, 0, light);
        pose.popPose();
    }

    @Override
    protected void scale(FlyBody fly, PoseStack pose, float partialTick) {
        pose.scale(SCALE, SCALE, SCALE);
    }
}
