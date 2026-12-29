package com.bigbug4.iching

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.bigbug4.iching.bridge.BridgeException
import com.bigbug4.iching.audio.AudioManager
import com.bigbug4.iching.bridge.IChingRepository
import com.bigbug4.iching.model.AnswerResult
import com.bigbug4.iching.model.ExportFile
import com.bigbug4.iching.model.LearningBasics
import com.bigbug4.iching.model.LearningBrief
import com.bigbug4.iching.model.LearningDetail
import com.bigbug4.iching.model.LearningRelations
import com.bigbug4.iching.model.LearningStats
import com.bigbug4.iching.model.QuizKind
import com.bigbug4.iching.model.QuizQuestion
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

enum class LearningTab(val label: String) {
    BASICS("入门"),
    READER("六十四卦"),
    RELATIONS("关系"),
    QUIZ("练习"),
}

/** 学习模块状态：与占卜主线（AppViewModel）完全独立，互不共享解读状态。 */
class LearningViewModel(
    application: Application,
    val audio: AudioManager,
) : AndroidViewModel(application) {

    private val app: Application get() = getApplication()
    private val context get() = getApplication<Application>()

    var tab by mutableStateOf(LearningTab.BASICS)
    var loading by mutableStateOf(false)
    var message by mutableStateOf<String?>(null)

    var basics by mutableStateOf<LearningBasics?>(null)

    var searchQuery by mutableStateOf("")
    var searchField by mutableStateOf("all")
    var searchItems by mutableStateOf<List<LearningBrief>>(emptyList())
    var searchTotal by mutableStateOf(64)
    var searchLoaded by mutableStateOf(false)

    var detail by mutableStateOf<LearningDetail?>(null)
    var detailLoading by mutableStateOf(false)

    var relationKey by mutableStateOf("111111")
    var relations by mutableStateOf<LearningRelations?>(null)
    var relationsLoaded by mutableStateOf(false)
    var allItems by mutableStateOf<List<LearningBrief>>(emptyList())

    var stats by mutableStateOf(LearningStats())

    var quizKinds by mutableStateOf<List<QuizKind>>(emptyList())
    var selectedKinds by mutableStateOf<Set<String>>(emptySet())
    var quizLimit by mutableStateOf(10)
    var questions by mutableStateOf<List<QuizQuestion>>(emptyList())
    var quizIndex by mutableStateOf(0)
    var selectedOption by mutableStateOf<String?>(null)
    var answer by mutableStateOf<AnswerResult?>(null)
    var quizActive by mutableStateOf(false)
    var quizMode by mutableStateOf("normal")
    var quizBusy by mutableStateOf(false)

    private var searchJob: Job? = null

    init {
        loadBasics()
        loadStats()
    }

    private fun errorText(exc: Throwable): String =
        if (exc is BridgeException) exc.message else (exc.message ?: exc.javaClass.simpleName)

    fun consumeMessage() {
        message = null
    }

    fun selectTab(next: LearningTab) {
        audio.stopSpeech()
        tab = next
        when (next) {
            LearningTab.BASICS -> if (basics == null) loadBasics()
            LearningTab.READER -> if (!searchLoaded) loadSearch()
            LearningTab.RELATIONS -> if (!relationsLoaded) loadRelations(relationKey)
            LearningTab.QUIZ -> {
                loadStats()
                if (quizKinds.isEmpty()) loadQuizKinds()
            }
        }
    }

    private fun loadBasics() {
        viewModelScope.launch {
            try {
                basics = IChingRepository.learningBasics(app)
            } catch (exc: Throwable) {
                message = "加载入门内容失败：${errorText(exc)}"
            }
        }
    }

    fun loadStats() {
        viewModelScope.launch {
            try {
                stats = IChingRepository.learningStats(app)
            } catch (exc: Throwable) {
                message = "读取学习进度失败：${errorText(exc)}"
            }
        }
    }

    // ---- 阅读器 ----

    fun updateSearch(query: String) {
        searchQuery = query
        scheduleSearch()
    }

    fun updateSearchField(field: String) {
        searchField = field
        scheduleSearch()
    }

    private fun scheduleSearch() {
        searchJob?.cancel()
        searchJob = viewModelScope.launch {
            delay(160)
            loadSearchInternal()
        }
    }

    fun loadSearch() {
        searchJob?.cancel()
        searchJob = viewModelScope.launch { loadSearchInternal() }
    }

    private suspend fun loadSearchInternal() {
        loading = true
        try {
            val result = IChingRepository.learningSearch(context, searchQuery, searchField)
            searchItems = result.items
            searchTotal = result.total
            searchLoaded = true
        } catch (exc: Throwable) {
            message = "检索失败：${errorText(exc)}"
        } finally {
            loading = false
        }
    }

    fun openDetail(hexKey: String) {
        audio.stopSpeech()
        if (detailLoading) return
        viewModelScope.launch {
            detailLoading = true
            try {
                detail = IChingRepository.learningDetail(app, hexKey, markRead = true)
            } catch (exc: Throwable) {
                message = "读取卦象详情失败：${errorText(exc)}"
            } finally {
                detailLoading = false
            }
        }
    }

    fun closeDetail() {
        audio.stopSpeech()
        detail = null
        loadSearch()
        loadStats()
    }

    private fun reloadDetail(markRead: Boolean = false) {
        val key = detail?.hexagram?.key ?: return
        viewModelScope.launch {
            try {
                detail = IChingRepository.learningDetail(app, key, markRead = markRead)
            } catch (exc: Throwable) {
                message = "刷新详情失败：${errorText(exc)}"
            }
        }
    }

    fun toggleBookmark() {
        val current = detail ?: return
        val key = current.hexagram.key
        val target = !current.bookmarked
        viewModelScope.launch {
            try {
                val state = IChingRepository.learningBookmark(app, key, target)
                detail = detail?.copy(bookmarked = state)
                message = if (state) "已加入学习书签" else "已取消书签"
                loadSearch()
                loadStats()
            } catch (exc: Throwable) {
                message = "书签操作失败：${errorText(exc)}"
            }
        }
    }

    fun addNote(text: String, onSaved: () -> Unit) {
        val key = detail?.hexagram?.key ?: return
        val trimmed = text.trim()
        if (trimmed.isEmpty()) {
            message = "笔记内容不能为空"
            return
        }
        if (trimmed.length > 2000) {
            message = "单条笔记不超过 2000 字"
            return
        }
        viewModelScope.launch {
            try {
                IChingRepository.learningNoteAdd(app, key, trimmed)
                onSaved()
                message = "笔记已保存"
                reloadDetail()
                loadStats()
            } catch (exc: Throwable) {
                message = "保存笔记失败：${errorText(exc)}"
            }
        }
    }

    fun deleteNote(noteId: Long) {
        viewModelScope.launch {
            try {
                IChingRepository.learningNoteDelete(app, noteId)
                message = "笔记已删除"
                reloadDetail()
                loadStats()
            } catch (exc: Throwable) {
                message = "删除笔记失败：${errorText(exc)}"
            }
        }
    }

    fun renderExportNotes(
        fmt: String,
        onReady: (ExportFile) -> Unit,
        onError: (String) -> Unit,
    ) {
        viewModelScope.launch {
            try {
                onReady(IChingRepository.learningExport(context, fmt))
            } catch (exc: Throwable) {
                onError("导出学习笔记失败：${errorText(exc)}")
            }
        }
    }

    // ---- 关系图谱 ----

    fun ensureCatalog() {
        if (allItems.isNotEmpty()) return
        viewModelScope.launch {
            try {
                allItems = IChingRepository.learningSearch(context, "", "all").items
            } catch (exc: Throwable) {
                message = "加载卦目失败：${errorText(exc)}"
            }
        }
    }

    fun loadRelations(hexKey: String) {
        relationKey = hexKey
        ensureCatalog()
        viewModelScope.launch {
            loading = true
            try {
                relations = IChingRepository.learningRelations(app, hexKey)
                relationsLoaded = true
            } catch (exc: Throwable) {
                message = "读取卦象关系失败：${errorText(exc)}"
            } finally {
                loading = false
            }
        }
    }

    // ---- 练习 ----

    private fun loadQuizKinds() {
        viewModelScope.launch {
            try {
                val kinds = IChingRepository.learningQuizKinds(app)
                quizKinds = kinds
                if (selectedKinds.isEmpty()) selectedKinds = kinds.map { it.id }.toSet()
            } catch (exc: Throwable) {
                message = "读取题型失败：${errorText(exc)}"
            }
        }
    }

    fun toggleKind(kind: String) {
        selectedKinds = if (kind in selectedKinds) selectedKinds - kind else selectedKinds + kind
    }

    fun toggleAllKinds() {
        selectedKinds = if (selectedKinds.size == quizKinds.size) emptySet() else quizKinds.map { it.id }.toSet()
    }

    fun updateQuizLimit(limit: Int) {
        quizLimit = limit
    }

    private fun startWith(loaded: List<QuizQuestion>, mode: String, emptyHint: String) {
        if (loaded.isEmpty()) {
            message = emptyHint
            return
        }
        questions = loaded
        quizIndex = 0
        selectedOption = null
        answer = null
        quizMode = mode
        quizActive = true
    }

    fun startQuiz() {
        if (quizBusy) return
        if (selectedKinds.isEmpty()) {
            message = "请至少选择一种题型"
            return
        }
        viewModelScope.launch {
            quizBusy = true
            try {
                val batch = IChingRepository.learningQuiz(context, selectedKinds.toList(), quizLimit)
                startWith(batch.questions, "normal", "没有可用题目，请调整题型或题量")
            } catch (exc: Throwable) {
                message = "生成题目失败：${errorText(exc)}"
            } finally {
                quizBusy = false
            }
        }
    }

    fun reviewWrong() {
        if (quizBusy) return
        viewModelScope.launch {
            quizBusy = true
            try {
                val wrong = IChingRepository.learningWrong(context)
                startWith(wrong, "wrong", "暂无错题，先完成一组练习吧")
            } catch (exc: Throwable) {
                message = "读取错题失败：${errorText(exc)}"
            } finally {
                quizBusy = false
            }
        }
    }

    fun chooseOption(option: String) {
        if (answer != null) return
        selectedOption = option
    }

    fun submitAnswer() {
        val q = currentQuestion() ?: return
        val chosen = selectedOption ?: return
        if (answer != null || quizBusy) return
        viewModelScope.launch {
            quizBusy = true
            try {
                val result = IChingRepository.learningAnswer(context, q.id, chosen)
                answer = result
                stats = result.stats
            } catch (exc: Throwable) {
                message = "提交答案失败：${errorText(exc)}"
            } finally {
                quizBusy = false
            }
        }
    }

    fun nextQuestion() {
        if (quizIndex < questions.size) quizIndex += 1
        selectedOption = null
        answer = null
    }

    fun exitQuiz() {
        quizActive = false
        questions = emptyList()
        quizIndex = 0
        selectedOption = null
        answer = null
        loadStats()
    }

    fun currentQuestion(): QuizQuestion? = questions.getOrNull(quizIndex)

    val quizFinished: Boolean get() = quizActive && quizIndex >= questions.size

    fun clearLearningData() {
        viewModelScope.launch {
            try {
                IChingRepository.learningClear(context)
                detail = null
                message = "已清空学习进度、书签与笔记"
                loadStats()
                if (searchLoaded) loadSearch()
                if (relationsLoaded) loadRelations(relationKey)
            } catch (exc: Throwable) {
                message = "清空学习数据失败：${errorText(exc)}"
            }
        }
    }

    // --------------------------------------------------------------------- //
    // 朗读（入门与 64 卦详情；仅用户点击触发，切页即停止）
    // --------------------------------------------------------------------- //

    fun stopSpeech() {
        audio.stopSpeech()
    }

    fun toggleBasicsSpeech() {
        if (audio.speaking) {
            audio.stopSpeech()
            return
        }
        viewModelScope.launch {
            try {
                val script = IChingRepository.speechBasics(app)
                if (!audio.speak(script)) message = audio.lastError ?: "当前设备无法朗读"
            } catch (exc: Throwable) {
                message = "朗读准备失败：${errorText(exc)}"
            }
        }
    }

    fun toggleDetailSpeech() {
        if (audio.speaking) {
            audio.stopSpeech()
            return
        }
        val current = detail ?: return
        viewModelScope.launch {
            try {
                val script = IChingRepository.speechLearningDetail(app, current.hexagram.key)
                if (!audio.speak(script)) message = audio.lastError ?: "当前设备无法朗读"
            } catch (exc: Throwable) {
                message = "朗读准备失败：${errorText(exc)}"
            }
        }
    }
}
