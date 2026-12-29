package mucha.minecraft.client;

import mucha.minecraft.Mucha;
import mucha.minecraft.FlyPanel;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.event.EntityRenderersEvent;

/** Część dla gracza: wygląd i panel. Serwer w ogóle nie ładuje tej klasy. */
@Mod(value = Mucha.ID, dist = Dist.CLIENT)
public final class MuchaClient {
    public MuchaClient(IEventBus modBus) {
        FlyPanel.setReceiver(FlyScreen::receive);
        modBus.addListener((EntityRenderersEvent.RegisterLayerDefinitions event) ->
            event.registerLayerDefinition(FlyModel.LAYER, FlyModel::createLayer));
        modBus.addListener((EntityRenderersEvent.RegisterRenderers event) ->
            event.registerEntityRenderer(Mucha.FLY.get(), FlyRenderer::new));
    }
}
