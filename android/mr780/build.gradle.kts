plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

/** The version is the number of commits in this repository, as in the DeviceLink app (app/build.gradle.kts). */
val commits: Int = try {
    providers.exec { commandLine("git", "rev-list", "--count", "HEAD") }.standardOutput.asText.get().trim().toInt()
} catch (e: Exception) {
    1
}

/**
 * The Magnat MR 780's own app: one amp, drawn like its front panel. It speaks the DeviceLink contract through
 * `core`, like the DeviceLink app, which keeps listing the amp too.
 */
android {
    namespace = "com.alemser.mr780"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.alemser.mr780"
        minSdk = 26
        targetSdk = 36
        versionCode = commits
        versionName = "1.$commits"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
        buildConfig = true      // the app's own update compares BuildConfig.VERSION_CODE with the releases
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
        unitTests.isIncludeAndroidResources = true      // the picture tests draw the real screens (Robolectric)
        unitTests.all { it.systemProperty("roborazzi.test.record", "true") }    // ...and write them to build/pictures
    }
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    implementation(project(":core"))
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.ui.tooling.preview)
    implementation(libs.compose.material3)
    implementation(libs.activity.compose)
    implementation(libs.core.ktx)
    implementation(libs.lifecycle.runtime.compose)
    implementation(libs.work.runtime)    // the heat alerts with the app closed (alerts/HeatWatch.kt)
    debugImplementation(libs.compose.ui.tooling)
    debugImplementation(libs.compose.ui.test.manifest)

    testImplementation(libs.junit)
    testImplementation(libs.coroutines.test)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test.junit4)
    testImplementation(libs.robolectric)
    testImplementation(libs.roborazzi)
    testImplementation(libs.roborazzi.compose)
}
