plugins {
    id("com.android.library")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.paddle.ocr"
    compileSdk = 35

    defaultConfig {
        minSdk = 26
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            consumerProguardFiles("proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    // v1.14.523 — همانِ K3: onnxruntime-android 1.28.0 (به‌جایِ 1.21.1) —
    // کرنل‌هایِ ARM64 (MLAS/NEON، کانولوشنِ int8) در 1.22..1.28 جهشِ سرعتِ
    // محسوسی دارند؛ همان libonnxruntime.so که K3 باندل میکند. فقط سرعت —
    // هیچ تغییری در منطقِ استخراج/پاکسازی. override: -PortVer=...
    implementation("com.microsoft.onnxruntime:onnxruntime-android:${(rootProject.findProperty("ortVer") as String?) ?: "1.28.0"}")
    implementation("org.opencv:opencv:4.11.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
}
