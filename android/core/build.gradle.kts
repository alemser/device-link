plugins {
    alias(libs.plugins.android.library)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.serialization)
}

/**
 * What the devices' apps share (docs/contract-v2.md): discovery, a bridge's routes, the Wi-Fi setup and the
 * updates. No screens: each app brings its own; of Compose only the runtime is here, for the state they watch.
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

/** The repository's licence and notice, into every app's assets (Licences.kt shows them). */
abstract class PackLicences : DefaultTask() {
    @get:InputFiles
    abstract val texts: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val into: DirectoryProperty

    @TaskAction
    fun pack() = texts.forEach { it.copyTo(into.file(it.name).get().asFile, overwrite = true) }
}

val packLicences = tasks.register<PackLicences>("packLicences") {
    texts.from(rootDir.resolve("../LICENSE"), rootDir.resolve("../NOTICE"))
}

androidComponents.onVariants { it.sources.assets?.addGeneratedSourceDirectory(packLicences, PackLicences::into) }

dependencies {
    api(libs.serialization.json)
    api(libs.coroutines.android)
    api(libs.okhttp)
    implementation(libs.core.ktx)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.runtime)

    testImplementation(libs.junit)
    testImplementation(libs.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
}
