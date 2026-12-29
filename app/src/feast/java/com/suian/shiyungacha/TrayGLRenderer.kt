package com.suian.shiyungacha

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.opengl.GLES30.*
import android.opengl.GLUtils
import com.suian.shiyungacha.TrayGLShaders as Shaders
import java.io.IOException
import java.nio.ByteBuffer

/** 所有资源只属于窗口的独立 EGLContext；销毁上下文一并释放，重接不复用旧名字。 */
internal class TrayGLRenderer(private val context: Context) {
    private val id = IntArray(1)
    private val scratch = IntArray(1)
    private val target = TrayGLResolve()
    private val camera = TrayGLCamera()
    private val hem = FloatArray(4)
    private val paperUV = FloatArray(3)
    private var paperTexture = 0
    private var paperFrame: ByteBuffer? = null
    private val dish = program(Shaders.dishVert, Shaders.dishFrag)
    private val mask = program(Shaders.maskVert, Shaders.maskFrag)
    private val shadow = program(Shaders.shadowVert, Shaders.shadowFrag)
    private val lag = glGetUniformLocation(dish, "lag")
    private val textured = glGetUniformLocation(dish, "textured")
    private val up = glGetUniformLocation(dish, "up")
    private val lift = glGetUniformLocation(shadow, "lift")
    private val dishPose = Transform(dish)
    private val shadowPose = Transform(shadow)
    private val cache = HashMap<String, Model>()
    // 一个窗口只取一次库视图；普通模型和手写签不触发读包。
    private val library by lazy(LazyThreadSafetyMode.NONE) {
        try {
            (context.applicationContext as? DiningRoom)?.packs?.open()
        } catch (_: java.io.IOException) {
            null
        }
    }
    // 同一窗口内的折签共用瓷碟、签架、落影。只在第一道无模型菜品预热时创建。
    private val card by lazy(LazyThreadSafetyMode.NONE) { upload(DishCardMesh.build()) }

    init {
        glGenFramebuffers(1, scratch, 0)
        glClearColor(0f, 0f, 0f, 0f)
        glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA)
        // 0 号纹理单元给模型或落影；1 号只在晚餐开匣时上传纸翼。窗口是预乘色。
    }

    private class Transform(program: Int) {
        private val eye = glGetUniformLocation(program, "eye")
        private val clip = glGetUniformLocation(program, "clip")
        private val opacity = glGetUniformLocation(program, "opacity")
        private val hem = glGetUniformLocation(program, "hem")
        private val paperUV = glGetUniformLocation(program, "paperUV")
        private var covered = false

        init {
            glUseProgram(program)
            glUniform1i(glGetUniformLocation(program, "paper"), 1)
        }

        // 两个程序各自保留 uniform。前景离场或中途跳过后清一次，常规食签墙无需更新。
        fun cover(line: FloatArray, uv: FloatArray) {
            val active = line[0] != 0f || uv[0] != 0f
            if (!covered && !active) return
            glUniform4fv(hem, 1, line, 0)
            glUniform3fv(paperUV, 1, uv, 0)
            covered = active
        }

        fun apply(orientation: FloatArray, projection: FloatArray, alpha: Float) {
            glUniformMatrix3fv(eye, 1, false, orientation, 0)
            glUniformMatrix4fv(clip, 1, false, projection, 0)
            glUniform1f(opacity, alpha)
        }
    }

    private data class Paint(val slot: TraySlot, val texture: Int)
    private data class Model(
        val vao: Int, val count: Int, val footprint: Int, val atlas: Int = 0,
        val materials: List<Paint> = emptyList(),
    )

    fun loaded(key: String) = key in cache

    fun prepare(key: String) {
        if (loaded(key)) return
        val face = DishCard.face(key)
        val foodId = face?.foodId ?: LegacyFoods.foodId(key)
        val tray = try {
            if (foodId != null) library?.tray(foodId) else null
        } catch (_: IOException) {
            null // 验后私有文件不可读时，按原签号退回签面或旧模型。
        }
        val model = if (tray != null) {
            val mesh = tray.mesh
            val edge = if (mesh.slots.count { it.mapped } > 2) 512 else 1024
            val materials = mesh.slots.map { slot ->
                val data = try { tray.texture(slot) } catch (_: IOException) { null }
                val texture = data?.let { PackImage.decode(it, edge) }?.let { atlas(it) } ?: 0
                Paint(slot, texture)
            }
            upload(mesh, tray.bytes).copy(materials = materials)
        } else if (face != null) {
            val photo = if (face.foodId != null) PackImage.preview(library, face.foodId, 512)
                else DishPhoto.read(context, face.photo)
            try {
                card.copy(atlas = atlas(DishCardFace.draw(face.title, photo)))
            } finally {
                photo?.recycle()
            }
        } else {
            val bytes = context.assets.open("feast/mesh/$key.tray").use { it.readBytes() }
            upload(TrayGLMesh.read(bytes), bytes)
        }
        val error = glGetError()
        check(error == GL_NO_ERROR) { "上传 $key 失败：GL 0x${error.toString(16)}" }
        cache[key] = model
    }

    private fun upload(mesh: TrayGLMesh, bytes: ByteArray? = null): Model {
        glGenVertexArrays(1, id, 0)
        val vao = id[0]
        glBindVertexArray(vao)
        glGenBuffers(1, id, 0)
        glBindBuffer(GL_ARRAY_BUFFER, id[0])
        glBufferData(GL_ARRAY_BUFFER, mesh.vertices.remaining(), mesh.vertices, GL_STATIC_DRAW)
        fun attribute(location: Int, size: Int, start: Int) {
            glEnableVertexAttribArray(location)
            glVertexAttribPointer(location, size, GL_FLOAT, false, TrayGLMesh.STRIDE, start * 4)
        }
        attribute(0, 3, 0)
        attribute(1, 3, 3)
        attribute(2, 4, 6)
        attribute(3, 4, 10)
        glGenBuffers(1, id, 0)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, id[0])
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, mesh.indices.remaining(), mesh.indices, GL_STATIC_DRAW)
        val footprint = footprint(mesh.indexCount)
        glBindVertexArray(0)
        val atlas = if (bytes != null && mesh.textureOffset < bytes.size) atlas(bytes, mesh.textureOffset) else 0
        return Model(vao, mesh.indexCount, footprint, atlas)
    }

    private fun texture(): Int {
        glGenTextures(1, id, 0)
        glBindTexture(GL_TEXTURE_2D, id[0])
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        return id[0]
    }

    private fun atlas(bytes: ByteArray, offset: Int): Int {
        val options = BitmapFactory.Options().apply {
            inPreferredConfig = Bitmap.Config.ARGB_8888
            inPremultiplied = false
        }
        return atlas(checkNotNull(BitmapFactory.decodeByteArray(bytes, offset, bytes.size - offset, options)))
    }

    private fun atlas(image: Bitmap): Int {
        try {
            val name = texture()
            // Bitmap 首行为 PNG 顶边；TR01 以此行作 v=0，不额外翻转。
            GLUtils.texImage2D(GL_TEXTURE_2D, 0, image, 0)
            // 图块各有 16px 出血，最小层仍须分开青花和蛋纹。
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAX_LEVEL, 4)
            glGenerateMipmap(GL_TEXTURE_2D)
            return name
        } finally {
            image.recycle()
        }
    }

    /** 遮罩只在首次上传生成；分开的杯碟、长盘、碗足都保留独立的落影。 */
    private fun footprint(count: Int): Int {
        val name = texture()
        glTexStorage2D(GL_TEXTURE_2D, 8, GL_RGBA8, 128, 128)
        glBindFramebuffer(GL_FRAMEBUFFER, scratch[0])
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, name, 0)
        check(glCheckFramebufferStatus(GL_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE)
        glViewport(0, 0, 128, 128)
        glClear(GL_COLOR_BUFFER_BIT)
        glUseProgram(mask)
        glEnable(GL_BLEND)
        glBlendEquation(GL_MAX)
        glDrawElements(GL_TRIANGLES, count, GL_UNSIGNED_INT, 0)
        glBlendEquation(GL_FUNC_ADD)
        glDisable(GL_BLEND)
        glBindFramebuffer(GL_FRAMEBUFFER, 0)
        glGenerateMipmap(GL_TEXTURE_2D)
        return name
    }

    private fun hasModel(items: List<TrayItem>): Boolean {
        for (i in items.indices) {
            val p = items[i].pose
            if (p.opacity > 0f && p.width > 0f) return true
        }
        return false
    }

    private fun paper(pixels: ByteBuffer?) {
        if (paperFrame === pixels) return
        paperFrame = pixels
        if (pixels == null) return
        glActiveTexture(GL_TEXTURE1)
        if (paperTexture == 0) {
            paperTexture = texture()
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexStorage2D(GL_TEXTURE_2D, 1, GL_R8, FoldFrame.WIDTH, FoldFrame.HEIGHT)
        }
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, FoldFrame.WIDTH, FoldFrame.HEIGHT,
            GL_RED, GL_UNSIGNED_BYTE, pixels)
        glActiveTexture(GL_TEXTURE0)
    }

    fun draw(frame: TrayGLFrame, width: Int, height: Int) {
        glViewport(0, 0, width, height)
        val h = frame.glHeight(height)
        if (h == 0 || !hasModel(frame.items)) {
            glBindFramebuffer(GL_FRAMEBUFFER, 0)
            glClear(GL_COLOR_BUFFER_BIT)
            return
        }
        frame.glHem(width, height, hem)
        frame.glPaper(width, height, paperUV)
        paper(frame.paper)
        target.begin(width, height)
        drawItems(frame, width, height, h)
        if (!target.finish()) drawItems(frame, width, height, h)
    }

    private fun drawItems(frame: TrayGLFrame, width: Int, height: Int, h: Int) {
        glClear(GL_COLOR_BUFFER_BIT or GL_DEPTH_BUFFER_BIT)
        glEnable(GL_SCISSOR_TEST)
        glScissor(0, frame.glBottom(height), width, h)

        // 影子只落在桌面，不染黑已入格的邻盘。
        glUseProgram(shadow)
        shadowPose.cover(hem, paperUV)
        glEnable(GL_BLEND)
        for (i in frame.items.indices) {
            val item = frame.items[i]
            val p = item.pose
            if (p.opacity <= 0f || p.width <= 0f) continue
            camera.set(p, frame.viewHeight)
            shadowPose.apply(camera.plane, camera.clip, p.opacity*p.opacity)
            glUniform2f(lift, 2f * p.lift / frame.viewHeight, p.lift / p.width)
            glBindTexture(GL_TEXTURE_2D, cache.getValue(item.key).footprint)
            glDrawArrays(GL_TRIANGLE_STRIP, 0, 4)
        }
        glDisable(GL_BLEND)

        glUseProgram(dish)
        dishPose.cover(hem, paperUV)
        glEnable(GL_DEPTH_TEST)
        val size = frame.items.size
        for (i in frame.items.indices) {
            val item = frame.items[i]
            val p = item.pose
            if (p.opacity <= 0f || p.width <= 0f) continue
            val model = cache.getValue(item.key)
            camera.set(p, frame.viewHeight)
            dishPose.apply(camera.eye, camera.clip, p.opacity)
            glUniform3fv(up, 1, camera.plane, 3)
            glUniform2f(lag, p.lagX, p.lagZ)
            glUniform1i(textured, if (model.atlas == 0) 0 else 1)
            glBindTexture(GL_TEXTURE_2D, model.atlas)
            glBindVertexArray(model.vao)
            // 同盘共享深度；后盘占据更近的独立区间，不为每只盘清整屏深度。
            glDepthRangef((size - i - 1f) / size, (size - i).toFloat() / size)
            if (p.opacity < 1f) {
                // 穿雾时先取最近表面，避免底、壁、汤面逐层叠加成不透明重影。
                glColorMask(false, false, false, false)
                glDrawElements(GL_TRIANGLES, model.count, GL_UNSIGNED_INT, 0)
                glColorMask(true, true, true, true)
                glDepthFunc(GL_EQUAL)
                glEnable(GL_BLEND)
            }
            if (model.materials.isEmpty()) {
                glDrawElements(GL_TRIANGLES, model.count, GL_UNSIGNED_INT, 0)
            } else {
                // 揭帘时深度预写也按整盘做；仅着色时分段，独立的 mip 不会串到相邻槽。
                for (j in model.materials.indices) {
                    val (slot, texture) = model.materials[j]
                    glUniform1i(textured, if (texture == 0) 0 else 1)
                    glBindTexture(GL_TEXTURE_2D, texture)
                    glDrawElements(GL_TRIANGLES, slot.indexCount, GL_UNSIGNED_INT, slot.firstIndex * 4)
                }
            }
            if (p.opacity < 1f) {
                glDepthFunc(GL_LESS)
                glDisable(GL_BLEND)
            }
        }
        glBindVertexArray(0)
        glDisable(GL_DEPTH_TEST)
        glDisable(GL_SCISSOR_TEST)
    }

    private fun program(vertex: String, fragment: String): Int {
        val program = glCreateProgram()
        fun attach(type: Int, source: String) {
            val shader = glCreateShader(type)
            glShaderSource(shader, source)
            glCompileShader(shader)
            glGetShaderiv(shader, GL_COMPILE_STATUS, id, 0)
            check(id[0] == GL_TRUE) { glGetShaderInfoLog(shader) }
            glAttachShader(program, shader)
            glDeleteShader(shader)
        }
        attach(GL_VERTEX_SHADER, vertex)
        attach(GL_FRAGMENT_SHADER, fragment)
        glLinkProgram(program)
        glGetProgramiv(program, GL_LINK_STATUS, id, 0)
        check(id[0] == GL_TRUE) { glGetProgramInfoLog(program) }
        return program
    }
}
