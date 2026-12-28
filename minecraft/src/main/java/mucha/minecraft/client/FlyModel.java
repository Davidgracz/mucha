package mucha.minecraft.client;

import mucha.minecraft.FlyBody;
import mucha.minecraft.Mucha;
import net.minecraft.client.model.HierarchicalModel;
import net.minecraft.client.model.geom.ModelLayerLocation;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.model.geom.PartPose;
import net.minecraft.client.model.geom.builders.CubeDeformation;
import net.minecraft.client.model.geom.builders.CubeListBuilder;
import net.minecraft.client.model.geom.builders.LayerDefinition;
import net.minecraft.client.model.geom.builders.MeshDefinition;
import net.minecraft.client.model.geom.builders.PartDefinition;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.Mth;

/** Wygląd muchy. Tekstury o tym samym układzie rysuje narzedzia/tekstury.py. */
final class FlyModel extends HierarchicalModel<FlyBody> {
    static final ModelLayerLocation LAYER =
        new ModelLayerLocation(ResourceLocation.fromNamespaceAndPath(Mucha.ID, "mucha"), "main");

    private static final float LEG_SPREAD = 0.75F;

    private final ModelPart root;
    private final ModelPart body;
    private final ModelPart head;
    private final ModelPart leftWing;
    private final ModelPart rightWing;
    private final ModelPart[] leftLegs = new ModelPart[3];
    private final ModelPart[] rightLegs = new ModelPart[3];

    FlyModel(ModelPart root) {
        super(RenderType::entityTranslucent);
        this.root = root;
        body = root.getChild("body");
        head = body.getChild("head");
        leftWing = body.getChild("left_wing");
        rightWing = body.getChild("right_wing");
        for (int i = 0; i < 3; i++) {
            leftLegs[i] = body.getChild("left_leg" + i);
            rightLegs[i] = body.getChild("right_leg" + i);
        }
    }

    static LayerDefinition createLayer() {
        MeshDefinition mesh = new MeshDefinition();
        PartDefinition body = mesh.getRoot().addOrReplaceChild(
            "body",
            CubeListBuilder.create().texOffs(0, 0).addBox(-2.5F, -2.0F, -2.5F, 5.0F, 4.0F, 5.0F),
            PartPose.offset(0.0F, 19.5F, 0.0F));
        body.addOrReplaceChild(
            "abdomen",
            CubeListBuilder.create().texOffs(0, 10).addBox(-2.5F, -2.0F, 0.0F, 5.0F, 4.0F, 6.0F),
            PartPose.offsetAndRotation(0.0F, 0.2F, 2.3F, -0.2F, 0.0F, 0.0F));
        body.addOrReplaceChild(
            "head",
            CubeListBuilder.create()
                .texOffs(22, 0).addBox(-2.0F, -2.0F, -3.0F, 4.0F, 4.0F, 3.0F)
                .texOffs(36, 0).addBox(1.0F, -2.3F, -3.3F, 2.0F, 3.0F, 3.0F)
                .texOffs(36, 0).mirror().addBox(-3.0F, -2.3F, -3.3F, 2.0F, 3.0F, 3.0F).mirror(false)
                .texOffs(46, 0).addBox(-0.5F, 1.5F, -2.5F, 1.0F, 2.0F, 1.0F),
            PartPose.offset(0.0F, 0.0F, -2.4F));
        // Skrzydło to płaska kostka 5 na 10, więc jej tekstura leży od (34, 10).
        // Odrobina grubości, żeby górna i dolna strona nie migały na zmianę.
        CubeDeformation thin = new CubeDeformation(0.02F);
        body.addOrReplaceChild(
            "left_wing",
            CubeListBuilder.create().texOffs(24, 10).addBox(0.0F, 0.0F, 0.0F, 5.0F, 0.0F, 10.0F, thin),
            PartPose.offset(1.0F, -2.1F, -0.5F));
        body.addOrReplaceChild(
            "right_wing",
            CubeListBuilder.create().texOffs(24, 10).mirror().addBox(-5.0F, 0.0F, 0.0F, 5.0F, 0.0F, 10.0F, thin),
            PartPose.offset(-1.0F, -2.1F, -0.5F));
        for (int i = 0; i < 3; i++) {
            float z = -1.7F + 1.7F * i;
            CubeListBuilder leg = CubeListBuilder.create().texOffs(52, 0).addBox(-0.5F, 0.0F, -0.5F, 1.0F, 4.0F, 1.0F);
            body.addOrReplaceChild("left_leg" + i, leg, PartPose.offset(2.0F, 1.5F, z));
            body.addOrReplaceChild("right_leg" + i, leg, PartPose.offset(-2.0F, 1.5F, z));
        }
        return LayerDefinition.create(mesh, 64, 32);
    }

    @Override
    public ModelPart root() {
        return root;
    }

    @Override
    public void setupAnim(FlyBody fly, float walk, float walkSpeed, float age, float headYaw, float headPitch) {
        root.getAllParts().forEach(ModelPart::resetPose);
        if (fly.isAsleep()) sleeping(age);
        else if (fly.isFlying()) flying(age);
        else sitting(age);
        if (!fly.isAsleep()) {
            head.yRot = headYaw * Mth.DEG_TO_RAD * 0.5F;
        }
    }

    private void flying(float age) {
        float beat = Mth.cos(age * 2.7F);
        wings(0.9F, 0.15F + beat * 0.75F);
        body.y += Mth.sin(age * 0.3F) * 0.5F;
        for (int i = 0; i < 3; i++) legs(i, 0.35F, 0.7F);
    }

    private void sitting(float age) {
        wings(0.12F, 0.0F);
        for (int i = 0; i < 3; i++) legs(i, LEG_SPREAD, (i - 1) * 0.5F);
        // Pocieranie przednich łapek, jak u prawdziwej muchy. To tylko wygląd.
        if (age % 120.0F < 40.0F) {
            float rub = Mth.sin(age * 1.2F) * 0.25F;
            leftLegs[0].xRot = -1.2F + rub;
            rightLegs[0].xRot = -1.2F - rub;
            leftLegs[0].zRot = 0.45F;
            rightLegs[0].zRot = -0.45F;
        }
    }

    private void sleeping(float age) {
        wings(0.05F, -0.12F);
        body.y += 1.7F + Mth.sin(age * 0.08F) * 0.15F;
        head.xRot = 0.35F;
        for (int i = 0; i < 3; i++) legs(i, 1.25F, (i - 1) * 0.5F);
    }

    /** spread: odchylenie na boki, lift: uniesienie końców. */
    private void wings(float spread, float lift) {
        leftWing.yRot = spread;
        rightWing.yRot = -spread;
        leftWing.zRot = -lift;
        rightWing.zRot = lift;
    }

    private void legs(int index, float spread, float swing) {
        leftLegs[index].zRot = -spread;
        rightLegs[index].zRot = spread;
        leftLegs[index].xRot = swing;
        rightLegs[index].xRot = swing;
    }
}
