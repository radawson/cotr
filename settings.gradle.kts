pluginManagement {
    repositories {
        gradlePluginPortal()
        maven("https://repo.papermc.io/repository/maven-public/")
    }
}

plugins {
    // Auto-provisions the Java toolchain (JDK 25) if not installed locally
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

rootProject.name = "CoinOfTheRealm"

// Shared Clockworx data library. Local checkouts expect a sibling clone at
// ../clockworx-data. GitHub Actions only checks out this repository, and the
// shared minecraft-plugin-ci workflow has no input that can clone extra
// repositories (build-args and working-directory cannot reach a sibling path).
// On GitHub Actions, clone the sibling before includeBuild so CI can resolve
// org.clockworx:clockworx-data.
val clockworxDataDir = file("../clockworx-data")
if (!clockworxDataDir.resolve("settings.gradle.kts").exists()) {
    val onGitHubActions = System.getenv("GITHUB_ACTIONS") == "true"
    if (!onGitHubActions) {
        throw GradleException(
            "clockworx-data is required at ${clockworxDataDir.canonicalPath}. " +
                "Clone https://github.com/radawson/clockworx-data.git beside this repository."
        )
    }
    logger.lifecycle("Cloning radawson/clockworx-data into ${clockworxDataDir.canonicalPath}")
    clockworxDataDir.parentFile.mkdirs()
    val cloneExit = ProcessBuilder(
        "git",
        "clone",
        "--depth",
        "1",
        "https://github.com/radawson/clockworx-data.git",
        clockworxDataDir.absolutePath
    ).inheritIO().start().waitFor()
    if (cloneExit != 0 || !clockworxDataDir.resolve("settings.gradle.kts").exists()) {
        throw GradleException(
            "Failed to clone clockworx-data into ${clockworxDataDir.canonicalPath}"
        )
    }
}

// Include the shared Clockworx data library as a composite build
includeBuild("../clockworx-data") {
    dependencySubstitution {
        substitute(module("org.clockworx:clockworx-data")).using(project(":"))
    }
}
