package mucha.minecraft;

import com.mojang.logging.LogUtils;
import net.minecraft.core.registries.Registries;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.MobCategory;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.config.ModConfig;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.EntityAttributeCreationEvent;
import net.neoforged.neoforge.registries.DeferredHolder;
import net.neoforged.neoforge.registries.DeferredRegister;
import org.slf4j.Logger;

/** Ciało Muchy w grze. Decyzje podejmuje jej mózg po drugiej stronie mostu. */
@Mod(Mucha.ID)
public final class Mucha {
    public static final String ID = "mucha";
    public static final Logger LOG = LogUtils.getLogger();

    private static final DeferredRegister<EntityType<?>> ENTITIES = DeferredRegister.create(Registries.ENTITY_TYPE, ID);

    public static final DeferredHolder<EntityType<?>, EntityType<FlyBody>> FLY = ENTITIES.register(
        "mucha",
        () -> EntityType.Builder.of(FlyBody::new, MobCategory.CREATURE)
            .sized(0.45F, 0.35F)
            .eyeHeight(0.2F)
            .clientTrackingRange(8)
            .build(ID + ":mucha"));

    public Mucha(IEventBus modBus, ModContainer container) {
        ENTITIES.register(modBus);
        modBus.addListener(FlyPanel::register);
        modBus.addListener((EntityAttributeCreationEvent event) -> event.put(FLY.get(), FlyBody.attributes().build()));
        // COMMON, a nie SERVER: ustawienia SERVER są wysyłane do graczy, a tu jest token.
        container.registerConfig(ModConfig.Type.COMMON, MuchaConfig.SPEC);
        NeoForge.EVENT_BUS.addListener(MuchaServer::onStarted);
        NeoForge.EVENT_BUS.addListener(MuchaServer::onStopping);
        NeoForge.EVENT_BUS.addListener(MuchaServer::onTick);
        // Na końcu, żeby Mucha nie słyszała wiadomości zablokowanych przez inne mody.
        NeoForge.EVENT_BUS.addListener(EventPriority.LOWEST, MuchaServer::onChat);
        NeoForge.EVENT_BUS.addListener(MuchaServer::onLogin);
        NeoForge.EVENT_BUS.addListener(MuchaCommand::register);
    }
}
