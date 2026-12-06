plugins {
    alias(libs.plugins.android.library)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.serialization)
}

/**
 * What every DeviceLink app shares (docs/contract-v2.md): discovery, a bridge's routes, the Wi-Fi setup and the
 * firmware updates. No screens: each app (`app`, `mr780`) brings its own.
 */
android {
    namespace = "com.alemser.amplink.core"
    compileSdk = 36

    defaultConfig {
        minSdk = 26
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    api(libs.serialization.json)
    api(libs.coroutines.android)
    api(libs.okhttp)
    implementation(libs.core.ktx)

    testImplementation(libs.junit)
    testImplementation(libs.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
}
