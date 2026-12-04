// AI-generated with ChatGPT Codex and Claude Code, 2026-11-28, reviewed by Jaewan Park and Sungmin Jo
import java.util.Properties
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.serialization)
    // Reads app/google-services.json, the app's Firebase project, for push notifications (Design 2.6.6) and telemetry.
    alias(libs.plugins.google.services)
    // Gives each build the ID that Crashlytics needs at start (Design 2.8, Telemetry).
    alias(libs.plugins.firebase.crashlytics)
    jacoco
}

// The Pix server (Design 2.8, Hosting and Configuration). Release builds, the store's build among them, use the AWS
// main server, which runs main; debug builds default to the AWS dev server, which runs dev. Both answer over HTTPS
// from any network, cellular data included. A debug build can use another server: set
// `pix.serverUrl` in local.properties (never committed) or pass -Ppix.serverUrl=...: a laptop on the test Wi-Fi
// (`http://192.168.0.10:8000/`), or the host machine as seen from the emulator (`http://10.0.2.2:8000/`). Release
// builds allow no plain HTTP (src/main/res/xml/network_security_config.xml), so their server must use HTTPS.
val localProperties = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}
val debugServerUrl: String = providers.gradleProperty("pix.serverUrl").orNull
    ?: localProperties.getProperty("pix.serverUrl")
    ?: "https://swpp26t10.3-105-185-251.sslip.io/"
val releaseServerUrl = "https://swpp26t10.15-134-147-114.sslip.io/"

// Debug builds only: `pix.relayOnly=true` makes WebRTC use the TURN relay even when a direct path exists, so the relay
// can be tried and measured on one Wi-Fi (Design 2.6.7).
val debugRelayOnly: Boolean = (
    providers.gradleProperty("pix.relayOnly").orNull ?: localProperties.getProperty("pix.relayOnly")
    )?.toBoolean() ?: false

// The web OAuth client of the team's Google Cloud project "Pix" (Design 2.8, Configuration). The app asks Google for
// ID tokens addressed to it, and both servers check them against the same ID in `PIX_GOOGLE_CLIENT_ID`. It is not a
// secret: every APK contains it.
// Crash reports and usage events (Design 2.8, Telemetry): release builds send them while the user allows it (Settings,
// FR-10.6). Debug builds send nothing, unless `pix.telemetry=true` is set in local.properties or passed as
// -Ppix.telemetry=true to see the events in Firebase's DebugView.
val debugTelemetry: Boolean = (
    providers.gradleProperty("pix.telemetry").orNull ?: localProperties.getProperty("pix.telemetry")
    )?.toBoolean() ?: false

val googleServerClientId = "572788944856-cr72pqlradqibnep626t672driie7537.apps.googleusercontent.com"

android {
    namespace = "com.lastpenguin.pix"
    compileSdk {
        version = release(36)
    }

    defaultConfig {
        applicationId = "com.lastpenguin.pix"
        minSdk = 29
        targetSdk = 36
        versionCode = 2
        versionName = "0.2.0"
        buildConfigField("String", "GOOGLE_SERVER_CLIENT_ID", "\"$googleServerClientId\"")
        buildConfigField("boolean", "RELAY_ONLY", "false")
        // Instrumented code on a phone or emulator (src/androidTest): so far only the AI module tests' measurements of
        // the person check, the outline, and the screenshot's cut (Testing Documentation 3.1), which need ML Kit on a
        // phone.
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        debug {
            buildConfigField("String", "SERVER_URL", "\"$debugServerUrl\"")
            buildConfigField("boolean", "RELAY_ONLY", "$debugRelayOnly")
            buildConfigField("boolean", "TELEMETRY", "$debugTelemetry")
            manifestPlaceholders["telemetry"] = "$debugTelemetry"
        }
        release {
            buildConfigField("String", "SERVER_URL", "\"$releaseServerUrl\"")
            buildConfigField("boolean", "TELEMETRY", "true")
            manifestPlaceholders["telemetry"] = "true"
            optimization {
                enable = false
            }
        }
    }
    buildFeatures {
        viewBinding = true
        buildConfig = true
    }
    androidResources {
        // English and Korean (FR-10.2), from the values folders and res/resources.properties, so the phone's
        // per-app language setting (Android 13+) offers both.
        generateLocaleConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    testOptions {
        // Android framework stubs (Log, SystemClock) return defaults in JVM tests instead of throwing.
        unitTests.isReturnDefaultValues = true
        // Robolectric tests (View, Canvas, touch, Material Slider) need the app's themes and resources.
        unitTests.isIncludeAndroidResources = true
        unitTests.all {
            // Print why a test failed, so a CI failure can be read from its log.
            it.testLogging.exceptionFormat = TestExceptionFormat.FULL
            // Robolectric reads FileDescriptor internals, which Java 17+ modules hide by default.
            it.jvmArgs("--add-opens=java.base/jdk.internal.access=ALL-UNNAMED")
            // Coverage (Testing Documentation 2.1.4): Robolectric loads classes without a source location,
            // and the JDK's internals must stay out of the agent, or the report is empty or the run fails.
            it.extensions.configure<JacocoTaskExtension> {
                isIncludeNoLocationClasses = true
                excludes = listOf("jdk.internal.*")
            }
        }
    }
    lint {
        // Pix runs on phones only. This check wants the camera marked optional for ChromeOS, but Pix needs it.
        disable += "PermissionImpliesUnsupportedChromeOsHardware"
    }
}

jacoco {
    toolVersion = libs.versions.jacoco.get()
}

// Line and branch coverage of the JVM and Robolectric tests (Testing Documentation 2.1.2–2.1.4):
// `./gradlew :app:jacocoTestReport`, then app/build/reports/jacoco/jacocoTestReport/html/index.html.
// Excluded (2.1.3): generated code (BuildConfig, R, ViewBinding), and the hand-written fakes that stand in for the
// module interfaces in tests. The debug source set is not compiled into the debug app classes used here.
val coverageExclusions = listOf(
    "**/BuildConfig.*",
    "**/R.class",
    "**/R$*.class",
    "**/databinding/**",
    "**/*Binding.class",
    "**/*Binding$*.class",
    "**/*Fake*.*",
)
tasks.register<JacocoReport>("jacocoTestReport") {
    group = "verification"
    description = "Line and branch coverage of the debug unit tests."
    dependsOn("testDebugUnitTest")
    val buildDir = layout.buildDirectory
    classDirectories.setFrom(
        files(
            buildDir.dir("intermediates/built_in_kotlinc/debug/compileDebugKotlin/classes"),
            buildDir.dir("intermediates/javac/debug/compileDebugJavaWithJavac/classes"),
        ).map { dir -> fileTree(dir) { exclude(coverageExclusions) } },
    )
    sourceDirectories.setFrom(files("src/main/java"))
    executionData.setFrom(buildDir.file("jacoco/testDebugUnitTest.exec"))
    reports {
        xml.required = true
        html.required = true
        csv.required = false
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.appcompat)
    implementation(libs.material)

    // Needed by the shared contracts (interfaces, models, messages, API).
    implementation(libs.androidx.camera.core)
    implementation(libs.androidx.camera.camera2)
    implementation(libs.androidx.camera.lifecycle)
    implementation(libs.androidx.camera.view)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.okhttp)
    implementation(libs.retrofit)

    // App shell: one activity, Navigation, Fragments with ViewModels (#2).
    implementation(libs.androidx.fragment.ktx)
    implementation(libs.androidx.lifecycle.viewmodel.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.navigation.fragment.ktx)
    implementation(libs.retrofit.kotlinx.serialization)

    // Real-time session (#8): WebRTC, and lifecycle-aware flow collection in Fragments.
    implementation(libs.webrtc)
    implementation(libs.androidx.activity.ktx)
    implementation(libs.androidx.lifecycle.process)

    // Reference guide (#5): on-device person segmentation, model from Google Play services.
    implementation(libs.mlkit.subject.segmentation)

    // The person check of the scene photo (Iter3-A7, FR-4.13): bundled models, so it works offline and at first use.
    implementation(libs.mlkit.pose.detection)
    implementation(libs.mlkit.face.detection)

    // Pose generation (#7): the remembered consent (FR-4.2), and candidate cells that keep the frame's 3:4 ratio.
    implementation(libs.androidx.datastore.preferences)
    implementation(libs.androidx.constraintlayout)

    // Accounts and friends (#54): Google sign-in through Credential Manager; the sign-in is kept in DataStore.
    implementation(libs.androidx.credentials)
    implementation(libs.androidx.credentials.play.services.auth)
    implementation(libs.googleid)

    // Invitations and friend requests (#119): push notifications through Firebase Cloud Messaging.
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    // Crash reports and usage events (Design 2.8, Telemetry), behind `telemetry/Telemetry`.
    implementation(libs.firebase.crashlytics)
    implementation(libs.firebase.analytics)

    // Other libraries from Design 1.2 are declared in gradle/libs.versions.toml.
    // Add them here when your module starts using them.

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.robolectric)
    testImplementation(libs.androidx.test.ext.junit)
    // Screen tests: FragmentScenario launches a Fragment in a debug-only activity under Robolectric.
    testImplementation(libs.androidx.fragment.testing)
    testImplementation(libs.androidx.navigation.testing)
    debugImplementation(libs.androidx.fragment.testing.manifest)
    // A real HTTP server on the JVM for the token refresh path, which lives in OkHttp's interceptor and
    // authenticator, and for the signaling socket's client.
    testImplementation(libs.okhttp.mockwebserver)
    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.runner)
}
