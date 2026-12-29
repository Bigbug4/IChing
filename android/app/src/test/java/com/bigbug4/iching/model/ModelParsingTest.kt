package com.bigbug4.iching.model

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import com.bigbug4.iching.audio.soundEvents
import org.junit.Test

/** JVM 单测：桥接 DTO 解析与卦象 key 转换（不依赖设备与 Python）。 */
class ModelParsingTest {

    @Test
    fun keyToLineValues_matchesGoldenVectorAndPolarity() {
        assertEquals(listOf(7, 7, 7, 7, 7, 7), keyToLineValues("111111"))
        assertEquals(listOf(8, 8, 8, 8, 8, 8), keyToLineValues("000000"))
        // 山天大畜 key=100111（上→初）对应初→上 [7,7,7,8,8,7]
        assertEquals(listOf(7, 7, 7, 8, 8, 7), keyToLineValues("100111"))
        assertEquals(emptyList<Int>(), keyToLineValues("1001"))
    }

    @Test
    fun parseReading_readsCastingPrimaryAndTransforms() {
        val snapshot = JSONObject(
            """
            {
              "casting": {"method": "coins3", "lines": [7,7,7,8,8,7], "seed": 42,
                          "question": "自检", "category": "general", "created_at": "2026-12-28T10:00:00+08:00"},
              "primary": {"number": 26, "key": "100111", "name": "山天大畜", "short_name": "大畜",
                          "upper": "艮", "lower": "乾", "judgment": "利贞", "lines": ["初九：有厉利已。"],
                          "use": null, "translation": "白话", "xiang": null, "keywords": ["积蓄"], "insight": "启示"},
              "changed": null,
              "transforms": {"cuo": {"number": 45, "key": "011000", "name": "泽地萃", "short_name": "萃",
                                     "upper": "兑", "lower": "坤", "judgment": "", "lines": [], "use": null,
                                     "translation": "", "xiang": null, "keywords": [], "insight": ""}},
              "focus_texts": [],
              "trace": [{"step": 1, "moving_count": 0, "rule_id": "zhuxi", "rule_text": "0 动看本卦卦辞",
                         "citation": "测试", "selections": ["primary:judgment"]}],
              "rule_profile_id": "zhuxi", "rule_profile_version": "1.0.0", "content_version": "1.0.0",
              "template_id": "general", "template_version": "1.0.0", "analysis": null
            }
            """.trimIndent(),
        )
        val reading = parseReading(snapshot)
        assertEquals(listOf(7, 7, 7, 8, 8, 7), reading.casting.lines)
        assertEquals(42L, reading.casting.seed)
        assertEquals("山天大畜", reading.primary.name)
        assertEquals(26, reading.primary.number)
        assertNull(reading.changed)
        assertNull(reading.primary.use)
        assertEquals("泽地萃", reading.cuo?.name)
        assertEquals(0, reading.trace.single().movingCount)
        assertTrue(reading.movingPositions.isEmpty())
    }

    @Test
    fun parseLearningDetail_readsHexagramTransformsNotesAndFlags() {
        val json = JSONObject(
            """
            {
              "hexagram": {"number": 1, "key": "111111", "name": "乾为天", "short_name": "乾",
                           "upper": "乾", "lower": "乾", "judgment": "元，亨，利，贞。",
                           "lines": ["初九：潜龙勿用。", "用九：见群龙无首，吉。"], "use": "用九：见群龙无首，吉。",
                           "translation": "白话", "xiang": "天行健", "keywords": ["刚健", "进取"],
                           "insight": "启示", "source": {"jing": "原文"}},
              "transforms": {"cuo": {"key": "000000", "number": 2, "name": "坤为地", "short_name": "坤",
                                     "upper": "坤", "lower": "坤", "keywords": ["包容"]},
                             "zong": {"key": "111111", "number": 1, "name": "乾为天", "short_name": "乾",
                                      "upper": "乾", "lower": "乾", "keywords": []},
                             "hu": {"key": "111111", "number": 1, "name": "乾为天", "short_name": "乾",
                                    "upper": "乾", "lower": "乾", "keywords": []}},
              "bookmarked": true, "is_read": true, "read_count": 2,
              "notes": [{"id": 7, "hex_key": "111111", "text": "天行健", "created_at": "2026-12-28T10:00:00+08:00",
                         "updated_at": "2026-12-28T10:05:00+08:00"}],
              "disclaimer": "文化学习参考 · 非占卜结论"
            }
            """.trimIndent(),
        )
        val detail = parseLearningDetail(json)
        assertEquals("乾为天", detail.hexagram.name)
        assertEquals(2, detail.hexagram.lines.size)
        assertEquals("原文", detail.hexagram.source["jing"])
        assertEquals("坤为地", detail.transforms["cuo"]?.name)
        assertTrue(detail.bookmarked)
        assertEquals(2, detail.readCount)
        assertEquals(7L, detail.notes.single().id)
        assertEquals("天行健", detail.notes.single().text)
        assertTrue(detail.disclaimer.startsWith("文化学习参考"))
    }

    @Test
    fun parseLearningSearchAndRelations() {
        val search = parseLearningSearch(
            JSONObject(
                """
                {"items": [{"key": "100111", "number": 26, "name": "山天大畜", "short_name": "大畜",
                            "upper": "艮", "lower": "乾", "keywords": ["积蓄"], "bookmarked": true, "read": true}],
                 "total": 64}
                """.trimIndent(),
            ),
        )
        assertEquals(64, search.total)
        val item = search.items.single()
        assertEquals("山天大畜", item.name)
        assertTrue(item.bookmarked)
        assertTrue(item.read)

        val relations = parseLearningRelations(
            JSONObject(
                """
                {"current": {"key": "000111", "number": 11, "name": "地天泰", "short_name": "泰",
                             "upper": "坤", "lower": "乾", "keywords": []},
                 "relations": {"cuo": {"key": "111000", "number": 12, "name": "天地否", "short_name": "否",
                                       "upper": "乾", "lower": "坤", "keywords": []},
                               "zong": {"key": "111000", "number": 12, "name": "天地否", "short_name": "否",
                                        "upper": "乾", "lower": "坤", "keywords": []},
                               "hu": {"key": "110001", "number": 54, "name": "雷泽归妹", "short_name": "归妹",
                                      "upper": "震", "lower": "兑", "keywords": []}},
                 "stats": {"total": 64, "cuo_pairs": 32, "zong_pairs": 36,
                           "self_zong": [{"key": "111111", "number": 1, "name": "乾为天", "short_name": "乾",
                                          "upper": "乾", "lower": "乾", "keywords": []}]}}
                """.trimIndent(),
            ),
        )
        assertEquals("地天泰", relations.current?.name)
        assertEquals("天地否", relations.target("zong")?.name)
        assertEquals("雷泽归妹", relations.target("hu")?.name)
        assertEquals(32, relations.stats.cuoPairs)
        assertEquals(36, relations.stats.zongPairs)
        assertEquals("乾为天", relations.stats.selfZong.single().name)
    }

    @Test
    fun parseQuizAndAnswer() {
        val batch = parseQuizBatch(
            JSONObject(
                """
                {"questions": [{"id": "ef1933ef4b398659", "kind": "key_to_name", "kind_label": "二进制 → 卦名",
                                "prompt": "二进制卦象 111111（上爻→初爻）对应哪一卦？",
                                "options": ["水天需", "乾为天", "水泽节", "天火同人"], "hex_key": "111111"}],
                 "answering_kinds": [{"id": "key_to_name", "label": "二进制 → 卦名"}]}
                """.trimIndent(),
            ),
        )
        val question = batch.questions.single()
        assertEquals("ef1933ef4b398659", question.id)
        assertEquals(4, question.options.size)
        assertEquals("key_to_name", batch.kinds.single().id)

        val answer = parseLearningAnswer(
            JSONObject(
                """
                {"correct": true, "answer": "乾为天", "explanation": "111111 为第1卦「乾为天」。",
                 "stats": {"total_attempts": 1, "correct_attempts": 1, "unique_questions": 1, "wrong_count": 0,
                           "read_hexagrams": 1, "bookmarks": 1, "notes": 1}}
                """.trimIndent(),
            ),
        )
        assertTrue(answer.correct)
        assertEquals("乾为天", answer.answer)
        assertEquals(1, answer.stats.totalAttempts)
        assertEquals(1, answer.stats.bookmarks)
    }

    @Test
    fun parseOnlineOutcome_readsSuccessAndFailure() {
        val success = parseOnlineOutcome(
            JSONObject(
                """{"ok": true, "text": "文化意象……", "model": "demo", "error_code": "",
                   "error_message": "", "elapsed_ms": 812.5, "notice": "AI 生成，仅供拓展思路"}""",
            ),
        )
        assertTrue(success.ok)
        assertEquals("文化意象……", success.text)
        assertEquals(812.5, success.elapsedMs, 0.001)

        val failure = parseOnlineOutcome(
            JSONObject(
                """{"ok": false, "text": "", "model": "", "error_code": "network",
                   "error_message": "无法连接在线服务，已保留离线解读", "elapsed_ms": 12.0, "notice": "AI 生成，仅供拓展思路"}""",
            ),
        )
        assertFalse(failure.ok)
        assertEquals("network", failure.errorCode)
        assertTrue(failure.errorMessage.contains("离线解读"))
    }

    @Test
    fun parseLearningBasics_readsSections() {
        val basics = parseLearningBasics(
            JSONObject(
                """{"disclaimer": "文化学习参考", "sections": [{"title": "一、阴阳与爻",
                   "paragraphs": ["阳爻称九", "阴爻称六"]}]}""",
            ),
        )
        assertEquals("文化学习参考", basics.disclaimer)
        assertEquals("一、阴阳与爻", basics.sections.single().title)
        assertEquals(2, basics.sections.single().paragraphs.size)
    }

    @Test
    fun parseSpeechScript_and_audioTimeline_matchDesktop() {
        val script = parseSpeechScript(
            JSONObject(
                """{"title": "第26卦 山天大畜", "segments": [
                   {"id": "summary", "label": "本卦概要", "text": "第26卦 山天大畜"},
                   {"id": "judgment", "label": "卦辞", "text": "利贞"}]}""",
            ),
        )
        assertEquals("第26卦 山天大畜", script.title)
        assertEquals(2, script.segments.size)
        assertEquals("第26卦 山天大畜 利贞", script.plainText)
        assertTrue(parseSettings(JSONObject("""{"sound_enabled": false, "sfx_volume": 0.4, "speech_rate": 1.2}""")).run {
            !soundEnabled && sfxVolume == 0.4 && speechRate == 1.2
        })

        val events = soundEvents(listOf(7, 7, 7, 8, 8, 7))
        assertEquals(14, events.size)
        assertEquals(0, events.first().offsetMs)
        assertEquals("intro", events.first().name)
        assertEquals(9480, events.last().offsetMs)
        assertEquals("complete", events.last().name)
        assertTrue(events.none { it.name == "line_moving" })
        assertTrue(soundEvents(listOf(9, 7, 7, 8, 8, 7)).any { it.name == "line_moving" })
    }
}
