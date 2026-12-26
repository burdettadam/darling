"""Fixed installation inputs for the disposable /opt generation only."""

LINKS = {
    "opt/sudo-upstream/bin/sudoedit": "sudo",
    "opt/sudo-upstream/libexec/sudo/libsudo_util.dylib": "libsudo_util.0.dylib",
}

POLICY = "opt/sudo-upstream/etc/sudoers"
INCLUDES = POLICY + ".d"
SAMPLE = POLICY + ".dist"
# d1b48c651cec19fe37d1f0d3299d2283fb0f88e4, with the isolated visudo
# and includedir paths. Never derive this digest from the build stream.
SAMPLE_SHA256 = "b1a31806da23f54dd06285d5f68863a2f2d567196c1629c03b1fa2bfeb082bb9"
