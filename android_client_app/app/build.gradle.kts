plugins {
    id("com.android.application")
}

android {
    namespace = "com.romrobotics.rhythmokie.client"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.romrobotics.rhythmokie.client"
        minSdk = 24
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("androidx.appcompat:appcompat:1.7.1")
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
}
