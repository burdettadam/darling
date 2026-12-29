// SPDX-License-Identifier: GPL-3.0-or-later
package io.github.burdettadam.darling.trial;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Bundle;
import android.os.IBinder;
import android.widget.Button;

public final class TrialActivity extends Activity implements ServiceConnection {
    private Button button;
    private boolean bound;
    private SessionService.Client client;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        button = new Button(this);
        button.setText("Run Darwin echo");
        button.setEnabled(false);
        button.setOnClickListener(view -> {
            button.setEnabled(false);
            button.setText("Running Darwin echo");
            client.run();
        });
        setContentView(button);
    }

    @Override protected void onStart() {
        super.onStart();
        bound = bindService(new Intent(this, SessionService.class), this, BIND_AUTO_CREATE);
        if (!bound) button.setText("Service unavailable");
    }

    @Override public void onServiceConnected(ComponentName name, IBinder binder) {
        client = (SessionService.Client) binder;
        client.observe(result -> {
            button.setText(result == null ? "Running Darwin echo" : result);
            button.setEnabled(result != null);
        });
    }

    @Override public void onServiceDisconnected(ComponentName name) {
        client = null;
        button.setEnabled(false);
        button.setText("Service disconnected");
    }

    @Override protected void onStop() {
        if (client != null) client.observe(null);
        client = null;
        button.setEnabled(false);
        if (bound) unbindService(this);
        bound = false;
        super.onStop();
    }
}
