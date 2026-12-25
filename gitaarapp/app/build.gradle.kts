import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.ksp)
}

// De sleutel staat nooit in git. Zoekplek: -Pgitaar.keystore=pad, GITAAR_KEYSTORE of keystore.properties.
val sleutelbestand = (findProperty("gitaar.keystore") as String? ?: System.getenv("GITAAR_KEYSTORE") ?: "keystore.properties")
    .let(rootProject::file)
val sleutel = Properties().apply { if (sleutelbestand.exists()) sleutelbestand.inputStream().use(::load) }

android {
    namespace = "nl.gitaarapp"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "nl.gitaarapp"
        minSdk = 26
        targetSdk = 37
        versionCode = 2
        versionName = "1.0"
    }

    signingConfigs {
        if (sleutel.isNotEmpty()) create("release") {
            storeFile = sleutelbestand.resolveSibling(sleutel.getProperty("bestand"))
            storePassword = sleutel.getProperty("wachtwoord")
            keyAlias = sleutel.getProperty("alias")
            keyPassword = sleutel.getProperty("wachtwoord")
        }
    }

    buildTypes {
        release {
            // Zonder R8: de app is klein en dit voorkomt verschillen die alleen op een toestel opvallen.
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures { compose = true }

    testOptions.unitTests {
        isIncludeAndroidResources = true
        all {
            it.maxHeapSize = "3g"
            it.maxParallelForks = 2
            // Schermafbeeldingen altijd opnieuw maken; ze zijn om naar te kijken, niet om te vergelijken.
            it.systemProperty("roborazzi.test.record", "true")
        }
    }
}

ksp { arg("room.schemaLocation", "$projectDir/schemas") }

dependencies {
    implementation(project(":kern"))
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.activity.compose)
    implementation(libs.lifecycle.viewmodel.compose)
    implementation(libs.lifecycle.runtime.compose)
    implementation(libs.navigation.compose)
    implementation(libs.core.ktx)
    implementation(libs.room.runtime)
    implementation(libs.room.ktx)
    ksp(libs.room.compiler)
    implementation(libs.datastore.preferences)
    implementation(libs.coroutines.android)

    testImplementation(libs.junit)
    testImplementation(libs.robolectric)
    testImplementation(libs.roborazzi)
    testImplementation(libs.roborazzi.compose)
    testImplementation(libs.test.core)
    testImplementation(libs.test.junit)
    testImplementation(libs.coroutines.test)
    testImplementation(platform(libs.compose.bom))
    testImplementation(libs.compose.ui.test)
    debugImplementation(libs.compose.ui.test.manifest)
}
