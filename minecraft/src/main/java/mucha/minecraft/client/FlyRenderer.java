package mucha.minecraft.client;

import com.mojang.blaze3d.vertex.PoseStack;
import mucha.minecraft.FlyBody;
import mucha.minecraft.Mucha;
import net.minecraft.client.renderer.entity.EntityRendererProvider;
import net.minecraft.client.renderer.entity.MobRenderer;
import net.minecraft.resources.ResourceLocation;

final class FlyRenderer extends MobRenderer<FlyBody, FlyModel> {
    private static final float SCALE = 0.6F;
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
    protected void scale(FlyBody fly, PoseStack pose, float partialTick) {
        pose.scale(SCALE, SCALE, SCALE);
    }
}
