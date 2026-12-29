package com.bigbug4.iching.model

import org.json.JSONObject

/** 朗读稿分段，与 Python services/speech_script.py 契约一致。 */
data class SpeechSegment(
    val id: String,
    val label: String,
    val text: String,
)

data class SpeechScript(
    val title: String,
    val segments: List<SpeechSegment>,
) {
    val plainText: String get() = segments.joinToString(" ") { it.text }
}

fun parseSpeechScript(json: JSONObject): SpeechScript {
    val arr = json.optJSONArray("segments") ?: org.json.JSONArray()
    val items = (0 until arr.length()).mapNotNull { i ->
        val obj = arr.optJSONObject(i) ?: return@mapNotNull null
        SpeechSegment(
            id = obj.optString("id", ""),
            label = obj.optString("label", ""),
            text = obj.optString("text", ""),
        )
    }
    return SpeechScript(title = json.optString("title", ""), segments = items)
}
