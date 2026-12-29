// SPDX-License-Identifier: GPL-3.0-or-later
package io.github.burdettadam.darling.trial;

import android.app.Service;
import android.content.Intent;
import android.os.Binder;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.Map;
import java.util.concurrent.Executor;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

public final class SessionService extends Service {
    // Serialize across service recreation too. Never overlap teardown with a new client.
    private static final Executor worker = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Client client = new Client();
    private volatile boolean cancelled;
    private Consumer<String> observer;
    private String result = "Run Darwin echo";

    final class Client extends Binder {
        void observe(Consumer<String> callback) {
            observer = callback;
            if (callback != null) callback.accept(result);
        }

        void run() {
            if (result == null || observer == null) return;
            cancelled = false;
            result = null;
            worker.execute(() -> {
                String outcome = trial();
                main.post(() -> {
                    result = outcome;
                    if (observer != null) observer.accept(result);
                });
            });
        }
    }

    @Override public IBinder onBind(Intent intent) { return client; }

    @Override public boolean onUnbind(Intent intent) {
        cancelled = true;
        observer = null;
        return false;
    }

    private String trial() {
        if (cancelled) return "Cancelled";
        File binaries = new File(getApplicationInfo().nativeLibraryDir);
        File launcher = new File(binaries, "libdarling.so");
        for (String name : new String[]{"libdarling.so", "libdarlingserver.so", "libmldr.so"}) {
            File file = new File(binaries, name);
            if (!file.isFile() || !file.canExecute()) return "Packaged runtime unavailable";
        }
        File home = getNoBackupFilesDir();
        File image = new File(home, "image");
        File echo = new File(image, "bin/echo");
        if (!echo.isFile()) return "ARM64 Darwin image missing";
        ProcessBuilder cli = new ProcessBuilder().directory(home);
        Map<String, String> env = cli.environment();
        env.clear();
        env.put("PATH", "/system/bin");
        env.put("HOME", home.getPath());
        env.put("TMPDIR", getCacheDir().getPath());
        env.put("DPREFIX", new File(home, "prefix").getPath());
        env.put("DARLING_NONROOT", "1");
        env.put("DARLING_LIBEXEC_PATH", image.getPath());
        File discard = new File("/dev/null");
        cli.redirectInput(discard).redirectError(discard);
        // Use the same exec operand as ordinary.sh. The launcher translates
        // the host image path and owns all server discovery and guest dispatch.
        boolean echoed;
        try {
            echoed = invoke(cli.command(launcher.getPath(), "exec", echo.getPath(), "resumed"), true);
        } catch (IOException | SecurityException error) {
            echoed = false;
        }
        // The command client can exit while its server is still alive.
        // Never claim completion unless the existing launcher confirms shutdown.
        try {
            if (!invoke(cli.command(launcher.getPath(), "shutdown").redirectOutput(discard), false))
                return "Guest shutdown unconfirmed";
        } catch (IOException | SecurityException error) {
            return "Guest shutdown unavailable";
        }
        if (cancelled) return "Cancelled";
        return echoed ? "Darwin echo returned resumed and stopped" : "Darwin echo unconfirmed";
    }

    private boolean invoke(ProcessBuilder cli, boolean command) throws IOException {
        Process process = cli.start();
        try (InputStream output = process.getInputStream()) {
            long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(command ? 100 : 30);
            while (!process.waitFor(100, TimeUnit.MILLISECONDS)) {
                if ((command && cancelled) || System.nanoTime() >= end) return false;
            }
            if (process.exitValue() != 0) return false;
            if (!command) return true;
            // No unbounded read waiting for a descriptor inherited by the server.
            String expected = "resumed\n";
            if (output.available() != expected.length()) return false;
            for (int i = 0; i < expected.length(); i++)
                if (output.read() != expected.charAt(i)) return false;
            return true;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return false;
        } finally {
            if (process.isAlive()) {
                process.destroyForcibly();
                try {
                    process.waitFor();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            }
        }
    }
}
