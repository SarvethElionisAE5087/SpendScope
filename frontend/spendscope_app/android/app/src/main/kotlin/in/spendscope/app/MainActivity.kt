// `in` is a Kotlin keyword, so it is escaped in the package name.
package `in`.spendscope.app

import android.content.ContentResolver
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.webkit.MimeTypeMap
import android.widget.Toast
import io.flutter.embedding.android.FlutterActivity
import java.io.File
import java.io.IOException

/**
 * Takes in "Share to SpendScope" (T-520) before the share plugin (receive_sharing_intent)
 * sees it.
 *
 * Android lets SpendScope read a shared image only through the content:// address the
 * sharing app gave it. The plugin turns some of those addresses into a raw storage path
 * that SpendScope may not read (a share from the Files app), and it crashed the app when
 * the address itself could not be read (found in the device checks on 2026-12-08 and
 * 2026-12-09). So the image is copied here into the app's private cache, and the plugin
 * is handed the copy. A share that cannot be read is dropped with a short message.
 */
class MainActivity : FlutterActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        // Start normally, as if opened from the launcher, when a share cannot be read.
        intent = takeInShare(intent) ?: Intent(this, MainActivity::class.java)
        super.onCreate(savedInstanceState)
    }

    override fun onNewIntent(intent: Intent) {
        val handedOn = takeInShare(intent) ?: return
        super.onNewIntent(handedOn)
    }

    /**
     * What to hand on for [intent]: the intent itself when it is not a share, a share of
     * a private copy of the image, or null when the shared image cannot be read.
     */
    private fun takeInShare(intent: Intent?): Intent? {
        if (intent?.action != Intent.ACTION_SEND) return intent
        val copy = sharedImage(intent)?.let { copyToCache(it, intent.type) }
        if (copy == null) {
            explainUnreadableShare()
            return null
        }
        return Intent(Intent.ACTION_SEND)
            .setClass(this, MainActivity::class.java)
            .setType(intent.type ?: "image/*")
            .putExtra(Intent.EXTRA_STREAM, Uri.fromFile(copy))
    }

    /** The shared content:// address. A file:// address could point into SpendScope's
     *  own private files, so it is refused. */
    private fun sharedImage(intent: Intent): Uri? {
        val uri = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent.getParcelableExtra(Intent.EXTRA_STREAM)
        }
        return uri?.takeIf { it.scheme == ContentResolver.SCHEME_CONTENT }
    }

    /**
     * Copies the shared image into a private folder that keeps only the latest share.
     * Shared images are a few MB at most, so this runs before the app starts drawing.
     */
    private fun copyToCache(source: Uri, mimeType: String?): File? {
        val folder = File(cacheDir, SHARED_IMAGES_FOLDER)
        folder.deleteRecursively()
        if (!folder.mkdirs()) return null
        val extension = MimeTypeMap.getSingleton().getExtensionFromMimeType(mimeType) ?: "img"
        val copy = File(folder, "shared-${System.currentTimeMillis()}.$extension")
        return try {
            val input = contentResolver.openInputStream(source) ?: return null
            input.use { stream -> copy.outputStream().use { stream.copyTo(it) } }
            copy
        } catch (_: SecurityException) {
            null
        } catch (_: IOException) {
            null
        }
    }

    private fun explainUnreadableShare() {
        Toast.makeText(
            this,
            "SpendScope could not open the shared image. Try sharing it again.",
            Toast.LENGTH_LONG,
        ).show()
    }

    private companion object {
        const val SHARED_IMAGES_FOLDER = "shared_images"
    }
}
