plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.google.devtools.ksp")
    id("com.google.dagger.hilt.android")
}

// Debug targets the emulator host loopback; release ships with NO backend configured
// (empty API_BASE_URL, BACKEND_CONFIGURED=false) so no placeholder or localhost address is
// published. Pass -Pscamstop.apiBaseUrl=https://host/api/v1/ to enable server sync in a build.
val apiBaseUrlOverride: String? = (project.findProperty("scamstop.apiBaseUrl") as String?)
    ?.takeIf { it.isNotBlank() }
val debugApiBaseUrl: String = apiBaseUrlOverride ?: "http://10.0.2.2:8000/api/v1/"
val releaseApiBaseUrl: String = apiBaseUrlOverride ?: ""
// Optional remote image-forensics Space; empty by default in release.
// Pass -Pfraudweave.forensicsBaseUrl=https://<owner>-<space>.hf.space/
val forensicsBaseUrlOverride: String? =
    (project.findProperty("fraudweave.forensicsBaseUrl") as String?)?.takeIf { it.isNotBlank() }
val debugForensicsBaseUrl: String = forensicsBaseUrlOverride ?: "http://10.0.2.2:7860/"
val releaseForensicsBaseUrl: String = forensicsBaseUrlOverride ?: ""
// Release signing stays out of the repo (zero-cost/secret policy): set these env vars
// on the release machine, otherwise assembleRelease emits an unsigned APK.
val releaseStoreFile: String? =
    providers.environmentVariable("SCAMSTOP_RELEASE_STORE_FILE").orNull?.takeIf { it.isNotBlank() }

android {
    namespace = "com.scamstop.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.scamstop.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 7
        versionName = "0.2.5"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        vectorDrawables { useSupportLibrary = true }
    }
    signingConfigs {
        if (releaseStoreFile != null) {
            create("release") {
                storeFile = file(releaseStoreFile)
                storePassword = providers.environmentVariable("SCAMSTOP_RELEASE_STORE_PASSWORD").orNull
                keyAlias = providers.environmentVariable("SCAMSTOP_RELEASE_KEY_ALIAS").orNull
                keyPassword = providers.environmentVariable("SCAMSTOP_RELEASE_KEY_PASSWORD").orNull
            }
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            buildConfigField("String", "API_BASE_URL", "\"$releaseApiBaseUrl\"")
            buildConfigField("Boolean", "BACKEND_CONFIGURED", (apiBaseUrlOverride != null).toString())
            buildConfigField("String", "IMAGE_FORENSICS_BASE_URL", "\"$releaseForensicsBaseUrl\"")
            buildConfigField("Boolean", "IMAGE_FORENSICS_CONFIGURED", (forensicsBaseUrlOverride != null).toString())
            if (releaseStoreFile != null) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
        debug {
            isMinifyEnabled = false
            buildConfigField("String", "API_BASE_URL", "\"$debugApiBaseUrl\"")
            buildConfigField("Boolean", "BACKEND_CONFIGURED", "true")
            buildConfigField("String", "IMAGE_FORENSICS_BASE_URL", "\"$debugForensicsBaseUrl\"")
            buildConfigField("Boolean", "IMAGE_FORENSICS_CONFIGURED", "true")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { compose = true; buildConfig = true }
    testOptions { unitTests.isIncludeAndroidResources = true }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}" }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    androidTestImplementation(composeBom)
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.navigation:navigation-compose:2.8.5")

    implementation("androidx.room:room-runtime:2.6.1")
    implementation("androidx.room:room-ktx:2.6.1")
    ksp("androidx.room:room-compiler:2.6.1")

    implementation("com.google.dagger:hilt-android:2.52")
    ksp("com.google.dagger:hilt-compiler:2.52")
    implementation("androidx.hilt:hilt-navigation-compose:1.2.0")
    implementation("androidx.hilt:hilt-work:1.2.0")
    ksp("androidx.hilt:hilt-compiler:1.2.0")

    implementation("androidx.work:work-runtime-ktx:2.10.0")

    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-gson:2.11.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.9.0")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test.espresso:espresso-core:3.6.1")
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-tooling")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}
