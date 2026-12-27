import com.suian.shiyungacha.DishMesh;
import java.io.*;
import java.nio.file.*;

/** 直接调用当前分支编出的 Kotlin 工厂。坐标与褶内遮蔽均取自同一次采样。 */
class WritePlates {
    static void save(Path target, String name, DishMesh mesh, float x, float y, float z) throws IOException {
        try (var out = new DataOutputStream(new BufferedOutputStream(
                Files.newOutputStream(target.resolve(name + ".bin"))))) {
            var positions = mesh.getXyz();
            var packed = mesh.getUv();
            var triangles = mesh.getIndices();
            out.writeBytes("SY01");
            out.writeInt(positions.length / 3);
            out.writeInt(triangles.length);
            for (int i=0; i<positions.length / 3; i++) {
                out.writeFloat(positions[i*3] + x);
                out.writeFloat(positions[i*3+1] + y);
                out.writeFloat(positions[i*3+2] + z);
                out.writeFloat((float)Math.floor(packed[i*2]) / 32);
            }
            for (short index : triangles) out.writeShort(index);
        }
    }

    public static void main(String[] args) throws IOException {
        var target = Files.createDirectories(Path.of(args[0]));
        var kitchen = DishMesh.Companion;
        for (int i=0; i<kitchen.getBuns().size(); i++) {
            var p = kitchen.getBuns().get(i);
            save(target, "bun"+i, kitchen.bun(i), p.getX(), 0, p.getZ());
        }
        save(target,"bowl",kitchen.bowl(),0,-1.105f,0);
        save(target,"egg",kitchen.egg(),0,-1.105f,0);
        save(target,"mince",kitchen.mince(),0,0,0);
    }
}
