// AI-generated with Claude Code, 2026-11-29, reviewed by Jaewan Park
package com.lastpenguin.pix.guide

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.Build
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import android.util.Log
import android.util.Size
import android.view.View
import androidx.core.graphics.createBitmap
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.lastpenguin.pix.generation.AndroidPoseImageCodec
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/**
 * The outline the phone draws around the person (FR-2.2) and the screenshot's cut (FR-2.10), measured on a real phone
 * for the AI module tests (Testing Documentation 3.1, Design 2.6.1). Like `PersonCheckEval`, it records and does not
 * pass or fail on accuracy: it fails only when a folder has no files, or when ML Kit's segmentation model is not on the
 * phone, which needs a phone and not the emulator, since the model comes from Google Play services. From the
 * repository's root, with one device connected and the folder that the Python side prepares,
 * `server/scripts/out/eval/phone/`, with `candidates/` and `screenshots/` in it:
 *
 *     (cd android && ./gradlew :app:installDebug :app:installDebugAndroidTest)
 *     adb push server/scripts/out/eval/phone/. /data/local/tmp/pix-eval-outline/
 *     adb shell am instrument -w -e class com.lastpenguin.pix.guide.OutlineEval#outlinesEveryCandidate \
 *         com.lastpenguin.pix.test/androidx.test.runner.AndroidJUnitRunner
 *     adb shell am instrument -w -e class com.lastpenguin.pix.guide.OutlineEval#cutsEveryScreenshot \
 *         com.lastpenguin.pix.test/androidx.test.runner.AndroidJUnitRunner
 *     adb pull /sdcard/Android/data/com.lastpenguin.pix/files/outline-eval server/scripts/out/eval/
 *
 * Gradle's `connectedDebugAndroidTest` would uninstall the app at the end, and `outline-eval/` with it. The files are
 * read through the instrumentation's shell, which can read what `adb push` left in `/data/local/tmp`; the app cannot.
 * Each test takes the files by name, skips the names already in its JSONL file, so a run that stopped can be started
 * again, and with `-e from <i> -e count <n>` before the runner's name takes only that slice of the sorted names.
 * `device.json` names the phone.
 *
 * - [outlinesEveryCandidate]: each `candidates/<name>.jpg` is decoded as the app decodes a candidate from the server
 *   and made into a guide as *Use this pose* makes it, by the maker `AppContainer` builds. `outlines.jsonl` has a line
 *   per candidate: the outcome, the time of `make`, the candidate's size, and for a guide its anchor and its mask's
 *   size. One guide is made first and not recorded, so ML Kit's start is in no candidate's time. `layers/<name>.png`
 *   holds, at the candidate's size, what Camera draws over the preview for that guide, the line and the tinted inside,
 *   for a script to lay over the candidate or over another photo.
 * - [cutsEveryScreenshot]: each `screenshots/<name>.png` or `.jpg` goes through what `make(uri, wholeImage = false)`
 *   runs up to the cut, and nothing after it: decoded as the maker decodes a picked photo, then `findScreenshotPhoto`.
 *   `cuts.jsonl` has a line per screenshot: the file's size and the decoded one, the cut in decoded pixels and as
 *   fractions of them (null when the screenshot is used whole), and the cut's time.
 *
 * Partitions, the outcomes and the inputs' kinds, which each line tells apart. Outlines: a guide made, no person found
 * (`NoPersonFoundException`), the guide failed (any other exception). Screenshots: cut, used whole; a PNG (1080 × 2400,
 * as the phone saves one), a JPEG (1080 × 2340, quality 80).
 */
@RunWith(AndroidJUnit4::class)
class OutlineEval {

    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context: Context = instrumentation.targetContext

    @Test
    fun outlinesEveryCandidate() = runBlocking<Unit> {
        val out = outputs()
        val lines = Lines(File(out, "outlines.jsonl"))
        val layers = File(out, "layers").apply { mkdirs() }
        val todo = slice(inputs(CANDIDATES, CANDIDATE_EXTENSIONS)).filter { nameOf(it) !in lines.done }
        Log.i(TAG, "outlines: ${lines.done.size} done before, ${todo.size} to do")

        // As AppContainer builds it, with ML Kit's segmenter.
        val app = context.applicationContext
        val maker = MlKitReferenceGuideMaker(app, SubjectSegmenter(app), OutlineExtractor())
        val outlines = GuideOutlines()
        // One guide first, not recorded: ML Kit's start is then in no candidate's time.
        todo.firstOrNull()?.let { stopWithoutModel(maker.make(candidate(it), GuideSource.GENERATED)) }

        var made = 0
        var noPerson = 0
        for ((index, file) in todo.withIndex()) {
            val name = nameOf(file)
            val candidate = candidate(file)
            // As *Use this pose* makes it: PoseLibrary.keep (line 72), or without the library
            // ReferenceViewModel.onCandidatePicked (line 295). The id the library gives the guide and forSituation
            // change neither the outline nor its place, so they are left out.
            val started = SystemClock.elapsedRealtimeNanos()
            val result = maker.make(candidate, GuideSource.GENERATED)
            val ms = millisSince(started)
            stopWithoutModel(result)
            val error = result.exceptionOrNull()
            val line = JSONObject()
                .put("name", name)
                .put(
                    "outcome",
                    when (error) {
                        null -> "made"
                        is NoPersonFoundException -> "no_person"
                        else -> "failed"
                    },
                )
                .put("ms", ms)
                .put("width", candidate.width)
                .put("height", candidate.height)
            val guide = result.getOrNull()
            when {
                guide != null -> {
                    made++
                    val anchor = checkNotNull(guide.anchor) { "$name: a guide without its anchor" }
                    val layer = layerOf(guide, outlines, candidate.width, candidate.height)
                    FileOutputStream(File(layers, "$name.png")).use {
                        check(layer.compress(Bitmap.CompressFormat.PNG, 100, it)) { "$name: the layer was not written" }
                    }
                    line.put("anchor", anchor.toJson())
                        .put("mask_width", guide.mask.width)
                        .put("mask_height", guide.mask.height)
                }

                error is NoPersonFoundException -> noPerson++

                error != null -> {
                    line.put("error", error.javaClass.name)
                    line.put("message", error.message ?: JSONObject.NULL)
                }
            }
            // The layer is written before its line, so a name in the file always has its layer.
            lines.add(line)
            progress("outlines", index + 1, todo.size)
        }
        Log.i(TAG, "outlines: made $made, no person $noPerson, failed ${todo.size - made - noPerson}, of ${todo.size}")
    }

    @Test
    fun cutsEveryScreenshot() {
        val out = outputs()
        val lines = Lines(File(out, "cuts.jsonl"))
        val todo = slice(inputs(SCREENSHOTS, SCREENSHOT_EXTENSIONS)).filter { nameOf(it) !in lines.done }
        Log.i(TAG, "cuts: ${lines.done.size} done before, ${todo.size} to do")

        val cache = File(context.cacheDir, "outline-eval").apply { mkdirs() }
        var cut = 0
        for ((index, file) in todo.withIndex()) {
            // The maker decodes a picked photo from its URI, so the screenshot becomes a file the app can open first.
            val copy = File(cache, file)
            copy.writeBytes(shell("cat $ROOT/$SCREENSHOTS/$file"))
            val (image, stored) = try {
                decode(Uri.fromFile(copy), file)
            } finally {
                copy.delete()
            }
            val started = SystemClock.elapsedRealtimeNanos()
            val photo = image.screenshotPhoto()
            val ms = millisSince(started)
            if (photo != null) cut++
            lines.add(
                JSONObject()
                    .put("name", nameOf(file))
                    .put("format", if (extensionOf(file) == "png") "png" else "jpeg")
                    .put("file_width", stored.width)
                    .put("file_height", stored.height)
                    .put("decoded_width", image.width)
                    .put("decoded_height", image.height)
                    .put("cut", photo?.toJson(image.width, image.height) ?: JSONObject.NULL)
                    .put("ms", ms),
            )
            progress("cuts", index + 1, todo.size)
        }
        Log.i(TAG, "cuts: cut $cut, whole ${todo.size - cut}, of ${todo.size}")
    }

    /**
     * [file] of `candidates/`, decoded as the app decodes a candidate from the server (RemotePoseGenerator, line 139).
     */
    private fun candidate(file: String): Bitmap {
        val bytes = shell("cat $ROOT/$CANDIDATES/$file")
        return checkNotNull(AndroidPoseImageCodec.decodeCandidate(bytes)) { "$file is not an image" }
    }

    /** Without the model every guide waits a minute and fails, which measures the phone's network, not the outline. */
    private fun stopWithoutModel(result: Result<ReferenceGuide>) {
        if (result.exceptionOrNull() is SegmentationModelUnavailableException) {
            throw AssertionError("No segmentation model on the phone: connect it to a network and run again")
        }
    }

    /**
     * What Camera draws over the preview for [guide] as it starts (Design 2.6.2), on a transparent [width]×[height]
     * image: [GuideOverlayView] itself, in a view of that size whose frame is the candidate, as the candidate is in the
     * scene photo's frame (FR-4.3). The default look, as `followLook` (GuideLookUi.kt) gives it to the overlay, and
     * guide-edit mode's tint (#271), so the image holds both the line and the inside. The guide is at its anchor, the
     * state that `GuideGeometry.start` places before its clamp, which would start a person under 0.21 of the frame's
     * height larger than they are in the candidate. A new view for each guide, since only the first guide a view
     * renders comes without its fade in.
     */
    private suspend fun layerOf(guide: ReferenceGuide, outlines: GuideOutlines, width: Int, height: Int): Bitmap {
        val look = GuideLook()
        val line = outlines.outline(guide, look.thickness)
        val inside = outlines.inside(guide)
        val anchor = checkNotNull(guide.anchor)
        val state = GuideState(guideId = guide.id, cx = anchor.centerX, cy = anchor.centerY, height = anchor.height)
        val layer = createBitmap(width, height)
        instrumentation.runOnMainSync {
            val overlay = GuideOverlayView(context)
            overlay.measure(exactly(width), exactly(height))
            overlay.layout(0, 0, width, height)
            overlay.frameAspect = width.toFloat() / height
            overlay.lineColor = look.color.argb
            overlay.restyle(guide, line)
            overlay.fill(guide, inside)
            overlay.filled = true
            overlay.render(guide, state)
            overlay.draw(Canvas(layer))
        }
        return layer
    }

    /**
     * `MlKitReferenceGuideMaker.decode` (lines 77–82), which is private: the same source and settings, so the bitmap is
     * the one the maker cuts. With it, the size the file holds, as the decoder reads it from the header.
     */
    private fun decode(uri: Uri, file: String): Pair<Bitmap, Size> {
        var stored: Size? = null
        val image = try {
            ImageDecoder.decodeBitmap(ImageDecoder.createSource(context.contentResolver, uri)) { decoder, info, _ ->
                stored = info.size
                decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
                decoder.setTargetSampleSize(decodeSampleSize(info.size.width, info.size.height))
            }
        } catch (e: IOException) {
            throw IllegalStateException("$file is not an image", e)
        }
        return image to checkNotNull(stored)
    }

    /**
     * `MlKitReferenceGuideMaker.screenshotPhoto` (lines 104–108), which is private: what runs between the maker's
     * `cut.start` and `cut.end` marks.
     */
    private fun Bitmap.screenshotPhoto(): PixelRect? {
        val pixels = IntArray(width * height)
        getPixels(pixels, 0, width, 0, 0, width, height)
        return findScreenshotPhoto(pixels, width, height)
    }

    /** The files of [folder] with one of [extensions], sorted by name; fails when there are none. */
    private fun inputs(folder: String, extensions: Set<String>): List<String> {
        val files = shell("ls $ROOT/$folder").decodeToString().lines().map { it.trim() }
            .filter { extensionOf(it) in extensions }
            .sortedBy(::nameOf)
        assertTrue("No files in $ROOT/$folder: push server/scripts/out/eval/phone there first", files.isNotEmpty())
        return files
    }

    /** The part of [files] that `-e from` and `-e count` name; all of them without either. */
    private fun slice(files: List<String>): List<String> {
        val arguments = InstrumentationRegistry.getArguments()
        val from = arguments.getString("from")?.toInt() ?: 0
        val count = arguments.getString("count")?.toInt() ?: files.size
        return files.drop(from).take(count)
    }

    /** `outline-eval/` in the app's external files, with `device.json` once. */
    private fun outputs(): File {
        val out = File(checkNotNull(context.getExternalFilesDir(null)), "outline-eval").apply { mkdirs() }
        val device = File(out, "device.json")
        if (!device.exists()) {
            val record = JSONObject()
                .put("manufacturer", Build.MANUFACTURER)
                .put("model", Build.MODEL)
                .put("sdk", Build.VERSION.SDK_INT)
            device.writeText(record.toString(2))
        }
        return out
    }

    private fun progress(what: String, done: Int, total: Int) {
        if (done % PROGRESS_EVERY == 0 || done == total) Log.i(TAG, "$what: $done of $total")
    }

    /** What a shell command prints, run as the shell user, which can read what `adb push` wrote. */
    private fun shell(command: String): ByteArray {
        val output = instrumentation.uiAutomation.executeShellCommand(command)
        return ParcelFileDescriptor.AutoCloseInputStream(output).use { it.readBytes() }
    }

    /**
     * A JSONL file of one line per name, each written and flushed at once. A line cut off by a run that stopped is
     * dropped when the file is opened again, so its name is done again.
     */
    private class Lines(private val file: File) {
        val done: MutableSet<String>

        init {
            val text = if (file.exists()) file.readText() else ""
            val written = text.lines().filter { it.isNotBlank() }
            val whole = written.mapNotNull { runCatching { JSONObject(it) }.getOrNull() }
            if (whole.size != written.size || (text.isNotEmpty() && !text.endsWith('\n'))) {
                file.writeText(whole.joinToString("") { "$it\n" })
            }
            done = whole.mapTo(mutableSetOf()) { it.getString("name") }
        }

        fun add(line: JSONObject) {
            file.appendText("$line\n")
            done += line.getString("name")
        }
    }

    private companion object {
        const val TAG = "OutlineEval"
        const val ROOT = "/data/local/tmp/pix-eval-outline"
        const val CANDIDATES = "candidates"
        const val SCREENSHOTS = "screenshots"
        const val PROGRESS_EVERY = 50
        val CANDIDATE_EXTENSIONS = setOf("jpg", "jpeg")
        val SCREENSHOT_EXTENSIONS = setOf("png", "jpg", "jpeg")

        fun nameOf(file: String): String = file.substringBeforeLast('.')

        fun extensionOf(file: String): String = file.substringAfterLast('.', "").lowercase()

        fun exactly(size: Int): Int = View.MeasureSpec.makeMeasureSpec(size, View.MeasureSpec.EXACTLY)

        /** Milliseconds since [startNanos] (`SystemClock.elapsedRealtimeNanos`), to a tenth. */
        fun millisSince(startNanos: Long): Double {
            val tenths = (SystemClock.elapsedRealtimeNanos() - startNanos) / 100_000L
            return tenths / 10.0
        }

        fun NormalizedRect.toJson(): JSONObject =
            JSONObject().put("left", left).put("top", top).put("right", right).put("bottom", bottom)

        /** In decoded pixels, and as fractions of the [width]×[height] image, as a screenshot's cut keeps it. */
        fun PixelRect.toJson(width: Int, height: Int): JSONObject = JSONObject()
            .put("left", left)
            .put("top", top)
            .put("right", right)
            .put("bottom", bottom)
            .put("relative", relativeTo(width, height).toJson())
    }
}
