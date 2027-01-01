package com.scamstop.app.data.evidence

import android.media.ExifInterface
import java.io.ByteArrayInputStream

internal data class LocalMetadataResult(
    val tags: Map<String, String>,
    val findings: List<LocalFinding>,
)

internal data class LocalFinding(
    val code: String,
    val severity: String,
    val message: String,
)

internal object LocalImageMetadata {
    private val EDITING_SOFTWARE = Regex(
        "photoshop|gimp|snapseed|picsart|canva|lightroom|pixlr|affinity|inkscape|figma|" +
            "paint|editor|meitu|faceapp|remaker|photoscape|coreldraw",
        RegexOption.IGNORE_CASE,
    )

    private val EXIF_TAGS = listOf(
        "Make",
        "Model",
        "Software",
        "ProcessingSoftware",
        "DateTime",
        "DateTimeOriginal",
        "DateTimeDigitized",
        "LensModel",
        "ImageDescription",
        "UserComment",
        "HostComputer",
    )

    fun read(bytes: ByteArray): LocalMetadataResult {
        val exif = runCatching { ExifInterface(ByteArrayInputStream(bytes)) }.getOrNull()
        val tags = linkedMapOf<String, String>()
        EXIF_TAGS.forEach { tag ->
            val value = exif?.let { runCatching { it.getAttribute(tag) }.getOrNull() }
            val clean = value?.replace('\u0000', ' ')?.trim()?.take(160)
            if (!clean.isNullOrEmpty()) tags[tag] = clean
        }
        val findings = mutableListOf<LocalFinding>()
        if (tags.isEmpty()) {
            findings += LocalFinding(
                "metadata_absent",
                "info",
                "No EXIF metadata found. Screenshots, messaging apps and edits commonly strip tags; this is not proof of manipulation.",
            )
            return LocalMetadataResult(tags, findings)
        }
        findings += LocalFinding(
            "metadata_present",
            "info",
            "EXIF metadata present: ${tags.size} readable tag(s).",
        )
        val make = tags["Make"]
        val model = tags["Model"]
        if (make != null || model != null) {
            findings += LocalFinding(
                "camera_metadata",
                "info",
                "Camera metadata: ${listOfNotNull(make, model).joinToString(" ").take(100)}.",
            )
        }
        val software = tags["Software"] ?: tags["ProcessingSoftware"]
        if (software != null) {
            val editing = EDITING_SOFTWARE.containsMatchIn(software)
            findings += LocalFinding(
                if (editing) "editing_software_tag" else "software_tag",
                if (editing) "medium" else "info",
                "Software tag: ${software.take(100)}${if (editing) " (editor tag; not proof of manipulation)" else ""}.",
            )
        }
        return LocalMetadataResult(tags, findings)
    }
}
