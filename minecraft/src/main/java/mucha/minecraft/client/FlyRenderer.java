package mucha.minecraft.client;

import com.mojang.blaze3d.vertex.PoseStack;
import java.util.List;
import mucha.minecraft.FlyBody;
import mucha.minecraft.Mucha;
import net.minecraft.client.Minecraft;
import net.minecraft.client.renderer.MultiBufferSource;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.MobRenderer;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.FormattedText;
import net.minecraft.network.chat.Style;
import net.minecraft.resources.ResourceLocation;

final class FlyRenderer extends MobRenderer<FlyBody, FlyModel> {
    private static final float SCALE = 0.6F;
    private static final int BUBBLE_WIDTH = 160;
    private static final float LINE_HEIGHT = 0.26F;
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
            super.renderNameTag(fly, Component.literal(lines.get(i).getString()), pose, buffer, light, partialTick);
            pose.popPose();
        }
    }

    @Override
    protected void scale(FlyBody fly, PoseStack pose, float partialTick) {
        pose.scale(SCALE, SCALE, SCALE);
    }
}
