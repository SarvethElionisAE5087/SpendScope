// `in` is a Kotlin keyword, so it is escaped in the package name.
package `in`.spendscope.app

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.widget.Toast
import io.flutter.embedding.android.FlutterActivity
import java.io.IOException

/**
 * Guards "Share to SpendScope" (T-520).
 *
 * The share plugin (receive_sharing_intent) reads a shared image as soon as the intent
 * arrives, and crashes the app if Android does not let SpendScope read it, for example
 * when the sharing app did not grant read access (found in the device check on
 * 2026-12-08). Such a share is dropped here, before the plugin sees it, with a short
 * message instead of a crash.
 */
class MainActivity : FlutterActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        if (!canReadSharedImage(intent)) {
            // Start normally, as if opened from the launcher.
            intent = Intent(this, MainActivity::class.java)
            explainUnreadableShare()
        }
        super.onCreate(savedInstanceState)
    }

    override fun onNewIntent(intent: Intent) {
        if (!canReadSharedImage(intent)) {
            explainUnreadableShare()
            return
        }
        super.onNewIntent(intent)
    }

    private fun sharedImage(intent: Intent?): Uri? {
        if (intent?.action != Intent.ACTION_SEND) return null
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            intent.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent.getParcelableExtra(Intent.EXTRA_STREAM)
        }
    }

    /** True for anything that is not a share, and for a share SpendScope may read. */
    private fun canReadSharedImage(intent: Intent?): Boolean {
        val uri = sharedImage(intent) ?: return true
        return try {
            contentResolver.openInputStream(uri)?.close()
            true
        } catch (_: SecurityException) {
            false
        } catch (_: IOException) {
            false
        }
    }

    private fun explainUnreadableShare() {
        Toast.makeText(
            this,
            "SpendScope could not open the shared image. Try sharing it again.",
            Toast.LENGTH_LONG,
        ).show()
    }
}
