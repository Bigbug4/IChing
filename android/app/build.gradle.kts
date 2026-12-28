import java.io.File
import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.chaquo.python")
}

// 构建机 Python 3.13 路径优先从 local.properties 的 python.build 读取（不提交），否则回退 PATH 中的 python
val localProps = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}
val buildPythonExe: String = localProps.getProperty("python.build")?.takeIf { it.isNotBlank() } ?: "python"

// Release 签名信息放在仓库外（D:\Android\keystore\keystore.properties），不入库
val keystorePropsFile: File? = localProps.getProperty("keystore.properties")
    ?.takeIf { it.isNotBlank() }
    ?.let { File(it) }
    ?.takeIf { it.exists() }
val keystoreProps = Properties().apply {
    if (keystorePropsFile != null) keystorePropsFile.inputStream().use { load(it) }
}

// ABI 可在命令行覆盖：-Piching.abiFilters=arm64-v8a（Release 发布包仅保留真机 ABI）
val abiFiltersList: List<String> = (
    providers.gradleProperty("iching.abiFilters").orNull
        ?: localProps.getProperty("abiFilters")
        ?: "arm64-v8a,x86_64"
    ).split(",").map { it.trim() }.filter { it.isNotEmpty() }

android {
    namespace = "com.bigbug4.iching"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.bigbug4.iching"
        minSdk = 28
        targetSdk = 36
        versionCode = 400
        versionName = "0.4.0"

        ndk {
            // 真机 ARM64 + 模拟器 x86_64；Release 可用 -Piching.abiFilters=arm64-v8a 仅保留真机 ABI
            abiFilters += abiFiltersList
        }
    }

    signingConfigs {
        if (keystorePropsFile != null) {
            create("release") {
                storeFile = File(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            if (keystorePropsFile != null) {
                signingConfig = signingConfigs.getByName("release")
            }
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlin {
        compilerOptions {
            jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }
}

chaquopy {
    defaultConfig {
        version = "3.13"
        // 构建期使用本机 Python 3.13（用于预编译 .pyc；不进入 APK）
        buildPython(buildPythonExe)
    }
    sourceSets {
        getByName("main") {
            // 直接复用仓库根 src/iching，避免复制核心与内容包导致漂移
            srcDir("../../src")
            exclude(
                "iching/ui/**",
                "iching/__main__.py",
                "iching/selftest.py",
            )
        }
    }
}

dependencies {
    // 与 AGP 8.13 / compileSdk 36 匹配的稳定版本；更新的 BOM 2026.12 需要 AGP 9.1+ 与 compileSdk 37
    val composeBom = platform("androidx.compose:compose-bom:2025.10.01")
    implementation(composeBom)
    androidTestImplementation(composeBom)

    implementation("androidx.core:core-ktx:1.17.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.9.4")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.9.4")
    implementation("androidx.activity:activity-compose:1.11.0")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")

    debugImplementation("androidx.compose.ui:ui-tooling")
    debugImplementation("androidx.compose.ui:ui-test-manifest")

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
    androidTestImplementation("androidx.test.ext:junit:1.3.0")
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
}
