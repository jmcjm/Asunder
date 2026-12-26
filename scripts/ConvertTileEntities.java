import com.mojang.serialization.Dynamic;
import net.minecraft.SharedConstants;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.NbtOps;
import net.minecraft.server.Bootstrap;
import net.minecraft.util.datafix.DataFixers;
import net.minecraft.util.datafix.fixes.References;

import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Upgrades the tile entities of the 1.12 objects with Minecraft's own data fixers.
 * Usage: java ConvertTileEntities.java &lt;folder with .nbt files&gt; &lt;output folder&gt;
 */
public class ConvertTileEntities {
    // The files hold numeric item ids, which the game converts for data older than version 102 only.
    private static final int NUMERIC_ITEM_IDS = 99;

    public static void main(String[] args) throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        int current = SharedConstants.getCurrentVersion().dataVersion().version();
        Path in = Path.of(args[0]), out = Path.of(args[1]);
        try (var files = Files.walk(in)) {
            for (Path file : files.filter(f -> f.toString().endsWith(".nbt")).sorted().toList()) {
                CompoundTag root = read(Files.readAllBytes(file));
                if (!root.contains("id")) {
                    root = root.getCompoundOrEmpty(root.keySet().iterator().next());
                }
                String id = root.getStringOr("id", "");
                // Flower pots and skulls are block states in 26.4.1; convert.py reads those files itself.
                if (id.equals("FlowerPot") || id.equals("Skull") || id.equals("minecraft:flower_pot") || id.equals("minecraft:skull")) {
                    continue;
                }
                var fixed = DataFixers.getDataFixer().update(References.BLOCK_ENTITY, new Dynamic<>(NbtOps.INSTANCE, root), NUMERIC_ITEM_IDS, current);
                CompoundTag result = (CompoundTag) fixed.getValue();
                // An empty 1.12 lock means none; 26.4.1 reads the field as an item predicate.
                if (result.getStringOr("Lock", "x").isEmpty()) {
                    result.remove("Lock");
                }
                // An item id without an item left the slot empty in 1.12; 26.4.1 reports it as an error.
                result.getList("Items").ifPresent(items -> items.removeIf(
                        item -> item instanceof CompoundTag tag && tag.getStringOr("id", "").equals("minecraft:air")));
                Path target = out.resolve(in.relativize(file));
                Files.createDirectories(target.getParent());
                NbtIo.writeCompressed(result, target);
            }
        }
    }

    private static CompoundTag read(byte[] bytes) throws Exception {
        if (bytes[0] == 0x1f) {
            return NbtIo.readCompressed(new ByteArrayInputStream(bytes), NbtAccounter.unlimitedHeap());
        }
        return NbtIo.read(new DataInputStream(new ByteArrayInputStream(bytes)), NbtAccounter.unlimitedHeap());
    }
}
