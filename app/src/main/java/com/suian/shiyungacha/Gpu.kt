package com.suian.shiyungacha

import android.content.res.AssetManager
import android.graphics.BitmapFactory
import android.view.Surface
import com.google.android.filament.*
import com.google.android.filament.android.TextureHelper
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** 每份顶点/索引/贴图只上传一次。反射、换景和剧情各自有实体实例。 */
internal class Geometry(val vertices: VertexBuffer, val indices: IndexBuffer, val count: Int)
internal class Prop(val mesh: Geometry, val color: Texture)

internal class Node(private val transforms: TransformManager, val id: Int, private val scene: Scene) {
    private val component = transforms.getInstance(id)
    private var visible = false

    init { check(component != 0) }

    fun move(matrix: FloatArray) = transforms.setTransform(component, matrix)

    fun show(enabled: Boolean) {
        if (visible == enabled) return
        if (enabled) scene.addEntity(id) else scene.removeEntity(id)
        visible = enabled
    }
}

internal class Plate(val target: RenderTarget, val color: Texture, val depth: Texture?)

internal class Gpu(val files: AssetManager, val engine: Engine) {
    val renderer = engine.createRenderer()
    private val entities = EntityManager.get()
    private val transforms = engine.transformManager
    private val cameraId = entities.create()
    val camera = engine.createCamera(cameraId)
    private val scenes = mutableListOf<Scene>()
    private val views = mutableListOf<View>()
    private val objects = mutableListOf<Int>()
    private val geometry = mutableListOf<Geometry>()
    private val targets = mutableListOf<RenderTarget>()
    private val textures = mutableListOf<Texture>()
    private val materials = mutableMapOf<String,Material>()
    private val instances = mutableListOf<MaterialInstance>()
    private val models = mutableMapOf<String, Prop>()
    val nearest = TextureSampler(TextureSampler.MagFilter.NEAREST,TextureSampler.WrapMode.CLAMP_TO_EDGE)
    val linear = TextureSampler(TextureSampler.MagFilter.LINEAR,TextureSampler.WrapMode.CLAMP_TO_EDGE)
    val tiled = TextureSampler(TextureSampler.MinFilter.LINEAR_MIPMAP_LINEAR,
        TextureSampler.MagFilter.LINEAR,TextureSampler.WrapMode.REPEAT)
    val mipClamp = TextureSampler(TextureSampler.MinFilter.LINEAR_MIPMAP_LINEAR,
        TextureSampler.MagFilter.LINEAR,TextureSampler.WrapMode.CLAMP_TO_EDGE)

    fun scene(): Scene = engine.createScene().also { scenes.add(it) }

    fun view(room: Scene): View = engine.createView().also {
        it.setCamera(camera)
        it.setScene(room)
        // 图集已烘焙色调与阴影，输出直接在显示色域中着色。
        it.setPostProcessingEnabled(false)
        it.setShadowingEnabled(false)
        views.add(it)
    }

    fun bytes(path: String) = files.open(path).use { it.readBytes() }
    private fun direct(n: Int) = ByteBuffer.allocateDirect(n).order(ByteOrder.nativeOrder())

    fun instance(name: String): MaterialInstance {
        val mat = materials.getOrPut(name) {
            val data = bytes("materials/$name.filamat")
            val buffer = direct(data.size).apply { put(data); flip() }
            Material.Builder().payload(buffer,data.size).build(engine)
        }
        return mat.createInstance().also { instances.add(it) }
    }

    private fun texture(w: Int,h: Int,mip: Boolean): Texture =
        Texture.Builder().width(w).height(h).levels(if(mip) 0xff else 1)
            .usage(Texture.Usage.DEFAULT or (if (mip) Texture.Usage.GEN_MIPMAPPABLE else 0))
            .sampler(Texture.Sampler.SAMPLER_2D).format(Texture.InternalFormat.RGBA8)
            .build(engine).also { textures.add(it) }

    /** 反射只需深度测试；摄影机还需采样真实深度；缩小的焦外底图没有深度附件。 */
    private fun target(view:View,w:Int,h:Int,useDepth:Boolean,readDepth:Boolean):Plate {
        val color = Texture.Builder().width(w).height(h)
            .usage(Texture.Usage.COLOR_ATTACHMENT or Texture.Usage.SAMPLEABLE)
            .format(Texture.InternalFormat.RGBA8).build(engine)
        val depth=if(!useDepth) null else Texture.Builder().width(w).height(h)
            .usage(Texture.Usage.DEPTH_ATTACHMENT or if(readDepth) Texture.Usage.SAMPLEABLE else 0)
            .format(Texture.InternalFormat.DEPTH24).build(engine)
        textures.add(color)
        val builder=RenderTarget.Builder().texture(RenderTarget.AttachmentPoint.COLOR,color)
        if(depth!=null) {
            textures.add(depth)
            builder.texture(RenderTarget.AttachmentPoint.DEPTH,depth)
        }
        val rt=builder.build(engine)
        targets.add(rt)
        view.renderTarget=rt
        view.viewport=Viewport(0,0,w,h)
        return Plate(rt,color,depth)
    }

    fun reflection(view:View,w:Int,h:Int) = target(view,w,h,true,false).color
    fun negative(view:View,w:Int,h:Int) = target(view,w,h,true,true)
    fun reduced(view:View,w:Int,h:Int) = target(view,w,h,false,false)

    /** 分辨率变更后，所有使用者都已绑定新纹理，再释放旧附件。 */
    fun retire(plate:Plate) {
        if(targets.remove(plate.target)) engine.destroyRenderTarget(plate.target)
        if(textures.remove(plate.color)) engine.destroyTexture(plate.color)
        plate.depth?.let { if(textures.remove(it)) engine.destroyTexture(it) }
    }

    fun field(name: String,w: Int,h: Int,mip: Boolean = false): Texture {
        val data = bytes("stage/$name.rgba")
        check(data.size == w*h*4)
        val buffer = direct(data.size).apply { put(data);flip() }
        return texture(w,h,mip).also {
            it.setImage(engine,0,Texture.PixelBufferDescriptor(buffer,Texture.Format.RGBA,Texture.Type.UBYTE))
            if (mip) it.generateMipmaps(engine)
        }
    }

    fun paint(data: ByteArray, mip: Boolean = true): Texture {
        val image = checkNotNull(BitmapFactory.decodeByteArray(data,0,data.size))
        return texture(image.width,image.height,mip).also {
            TextureHelper.setBitmap(engine,it,0,image)
            if (mip) it.generateMipmaps(engine)
        }
    }

    fun model(name: String): Prop = models.getOrPut(name) {
        val data = StageMesh.parse(bytes("stage/$name.glb"))
        val geo = upload(data.xyz,data.uv,data.vertexCount,data.indices,data.indexCount,data.large)
        Prop(geo,paint(data.texture,name != "lane"))
    }

    fun shape(xyz: FloatArray, idx: ShortArray, uv: FloatArray? = null): Geometry {
        val positions = direct(xyz.size*4).apply { asFloatBuffer().put(xyz) }
        val map = uv?.let { direct(it.size*4).apply { asFloatBuffer().put(it) } }
        val faces = direct(idx.size*2).apply { asShortBuffer().put(idx) }
        return upload(positions,map,xyz.size/3,faces,idx.size,false)
    }

    private fun upload(positions: ByteBuffer,uv: ByteBuffer?,count: Int,faces: ByteBuffer,
                       num: Int,large: Boolean): Geometry {
        val vb = VertexBuffer.Builder().vertexCount(count).bufferCount(if (uv == null) 1 else 2)
            .attribute(VertexBuffer.VertexAttribute.POSITION,0,VertexBuffer.AttributeType.FLOAT3,0,12)
        if (uv != null) vb.attribute(VertexBuffer.VertexAttribute.UV0,1,VertexBuffer.AttributeType.FLOAT2,0,8)
        val vertices = vb.build(engine)
        vertices.setBufferAt(engine,0,positions)
        if (uv != null) vertices.setBufferAt(engine,1,uv)
        val ib = IndexBuffer.Builder().indexCount(num).bufferType(if (large)
            IndexBuffer.Builder.IndexType.UINT else IndexBuffer.Builder.IndexType.USHORT).build(engine)
        ib.setBuffer(engine,faces)
        return Geometry(vertices,ib,num).also { geometry.add(it) }
    }

    fun node(scene: Scene, mesh: Geometry, paint: MaterialInstance, priority: Int, visible: Boolean = true): Node {
        val id = entities.create()
        transforms.create(id)
        RenderableManager.Builder(1)
            .geometry(0,RenderableManager.PrimitiveType.TRIANGLES,mesh.vertices,mesh.indices,0,mesh.count)
            .material(0,paint).priority(priority).culling(false).castShadows(false)
            .receiveShadows(false).build(engine,id)
        objects.add(id)
        return Node(transforms,id,scene).also { it.show(visible) }
    }

    val screen = shape(floatArrayOf(-1f,-1f,0f, 3f,-1f,0f, -1f,3f,0f), shortArrayOf(0,1,2))
    val grain = field("grain",512,512,true)

    fun close() {
        views.forEach(engine::destroyView)
        engine.destroyRenderer(renderer)
        scenes.forEach(engine::destroyScene)
        for (id in objects) { engine.destroyEntity(id); entities.destroy(id) }
        engine.destroyCameraComponent(cameraId)
        entities.destroy(cameraId)
        instances.forEach(engine::destroyMaterialInstance)
        materials.values.forEach(engine::destroyMaterial)
        targets.forEach(engine::destroyRenderTarget)
        textures.forEach(engine::destroyTexture)
        geometry.forEach { engine.destroyIndexBuffer(it.indices); engine.destroyVertexBuffer(it.vertices) }
        engine.destroy()
    }
}
