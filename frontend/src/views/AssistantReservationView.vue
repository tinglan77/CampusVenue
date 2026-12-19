<script setup>
import { ElMessage } from 'element-plus'
import { nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  cancelAssistantDraft,
  confirmAssistantDraft,
  createAssistantConversation,
  createAssistantDraft,
  getAssistantConversation,
  getAssistantConversations,
  sendAssistantMessage,
} from '../api'
import { clockFromIso, formatCampusDateTime } from '../utils/campus-time'

const router = useRouter()
const history = ref([])
const conversation = ref(null)
const inputMessage = ref('')
const loadingHistory = ref(false)
const creating = ref(false)
const sending = ref(false)
const draftingVenueId = ref(null)
const confirming = ref(false)
const cancellingDraft = ref(false)
const errorMessage = ref('')
const confirmedReservation = ref(null)
const messageListRef = ref()
const inputRef = ref()

async function loadHistory() {
  loadingHistory.value = true
  try {
    const result = await getAssistantConversations({ page: 1, page_size: 20 })
    history.value = result.items
  } catch (error) {
    errorMessage.value = error.message || '历史对话加载失败'
  } finally {
    loadingHistory.value = false
  }
}

async function openConversation(id) {
  errorMessage.value = ''
  confirmedReservation.value = null
  try {
    conversation.value = await getAssistantConversation(id)
    await scrollMessages()
  } catch (error) {
    errorMessage.value = error.message || '对话加载失败'
  }
}

async function newConversation() {
  creating.value = true
  errorMessage.value = ''
  confirmedReservation.value = null
  try {
    conversation.value = await createAssistantConversation()
    await loadHistory()
    await nextTick()
    inputRef.value?.focus()
  } catch (error) {
    errorMessage.value = error.message || '新建对话失败'
  } finally {
    creating.value = false
  }
}

async function scrollMessages() {
  await nextTick()
  if (messageListRef.value) {
    messageListRef.value.scrollTop = messageListRef.value.scrollHeight
  }
}

async function sendMessage() {
  const text = inputMessage.value.trim()
  if (!text || sending.value) return
  if (text.length > 2000) {
    errorMessage.value = '单条消息不能超过 2000 个字符'
    return
  }
  if (!conversation.value) await newConversation()
  if (!conversation.value) return

  sending.value = true
  errorMessage.value = ''
  confirmedReservation.value = null
  try {
    conversation.value = await sendAssistantMessage(conversation.value.conversation_id, text)
    inputMessage.value = ''
    await loadHistory()
    await scrollMessages()
  } catch (error) {
    errorMessage.value = error.message || '消息发送失败'
  } finally {
    sending.value = false
  }
}

async function selectVenue(recommendation) {
  if (!recommendation.fully_matched || draftingVenueId.value) return
  draftingVenueId.value = recommendation.venue_id
  errorMessage.value = ''
  try {
    await createAssistantDraft(
      conversation.value.conversation_id,
      recommendation.venue_id,
    )
    conversation.value = await getAssistantConversation(
      conversation.value.conversation_id,
    )
    ElMessage.success('预约草稿已生成，请确认后才会创建真实预约')
    await scrollMessages()
  } catch (error) {
    errorMessage.value = error.message || '生成预约草稿失败'
    if (conversation.value) {
      conversation.value = await getAssistantConversation(
        conversation.value.conversation_id,
      )
    }
  } finally {
    draftingVenueId.value = null
  }
}

async function confirmReservation() {
  if (!conversation.value?.pending_draft || confirming.value) return
  confirming.value = true
  errorMessage.value = ''
  try {
    confirmedReservation.value = await confirmAssistantDraft(
      conversation.value.conversation_id,
    )
    conversation.value = await getAssistantConversation(
      conversation.value.conversation_id,
    )
    await loadHistory()
    ElMessage.success(`预约 #${confirmedReservation.value.reservation_id} 已提交`)
    await scrollMessages()
  } catch (error) {
    errorMessage.value = error.message || '确认预约失败'
    if (conversation.value) {
      conversation.value = await getAssistantConversation(
        conversation.value.conversation_id,
      )
    }
  } finally {
    confirming.value = false
  }
}

async function modifyDraft() {
  if (!conversation.value?.pending_draft || cancellingDraft.value) return
  cancellingDraft.value = true
  try {
    await cancelAssistantDraft(conversation.value.conversation_id)
    conversation.value = await getAssistantConversation(
      conversation.value.conversation_id,
    )
    ElMessage.info('草稿已取消，请在输入框描述要修改的条件')
    await nextTick()
    inputRef.value?.focus()
  } catch (error) {
    errorMessage.value = error.message || '取消草稿失败'
  } finally {
    cancellingDraft.value = false
  }
}

function timeRange(requirement) {
  if (!requirement?.start_time && !requirement?.end_time) return '待补充'
  return `${clockFromIso(`0000-00-00T${requirement.start_time || '00:00:00'}`)}—${
    requirement.end_time
      ? clockFromIso(`0000-00-00T${requirement.end_time}`)
      : '待补充'
  }`
}

async function restoreSession() {
  await loadHistory()
  if (history.value.length && !conversation.value) {
    await openConversation(history.value[0].id)
  }
}

onMounted(restoreSession)
</script>

<template>
  <section class="assistant-page">
    <aside class="history-panel">
      <div class="history-heading">
        <div>
          <p>AI CONCIERGE</p>
          <h1>预约助手</h1>
        </div>
        <el-button type="primary" :loading="creating" @click="newConversation">
          新建对话
        </el-button>
      </div>
      <p class="history-tip">对话只属于当前账号，助手推荐全部来自真实场地数据库。</p>
      <el-skeleton v-if="loadingHistory" :rows="4" animated />
      <el-empty v-else-if="!history.length" description="暂无历史对话" :image-size="60" />
      <button
        v-for="item in history"
        v-else
        :key="item.id"
        class="history-item"
        :class="{ active: conversation?.conversation_id === item.id }"
        @click="openConversation(item.id)"
      >
        <strong>{{ item.title }}</strong>
        <span>{{ formatCampusDateTime(item.updated_at) }}</span>
      </button>
    </aside>

    <main class="chat-panel">
      <el-alert
        v-if="errorMessage"
        class="page-error"
        :title="errorMessage"
        type="error"
        :closable="false"
        show-icon
      />

      <div v-if="!conversation && !loadingHistory" class="welcome">
        <div class="assistant-avatar">AI</div>
        <h2>告诉我你想预约什么场地</h2>
        <p>例如：“明天下午两点到四点，20个人，找有投影仪的教室，用于项目讨论。”</p>
        <el-button type="primary" size="large" @click="newConversation">
          开始新对话
        </el-button>
        <RouterLink to="/venues">或者使用普通场地浏览</RouterLink>
      </div>

      <template v-else-if="conversation">
        <div ref="messageListRef" class="message-list">
          <div v-if="!conversation.messages.length" class="assistant-empty">
            你好，请描述日期、时间、人数、场地类型、所需设施和使用目的。
          </div>
          <div
            v-for="(message, index) in conversation.messages"
            :key="`${index}-${message.created_at}`"
            class="message"
            :class="message.role"
          >
            <span>{{ message.role === 'assistant' ? 'AI' : '我' }}</span>
            <div>
              <p>{{ message.content }}</p>
              <time>{{ formatCampusDateTime(message.created_at) }}</time>
            </div>
          </div>

          <el-alert
            v-if="conversation.status === 'AI_UNAVAILABLE'"
            title="AI 当前不可用，普通场地预约功能仍可正常使用"
            type="warning"
            :closable="false"
            show-icon
          >
            <el-button type="primary" @click="router.push('/venues')">
              前往普通预约
            </el-button>
          </el-alert>
        </div>

        <section v-if="conversation.extracted_requirements" class="requirements-card">
          <div class="section-heading">
            <strong>助手理解的条件</strong>
            <small>如理解有误，直接继续发送修改要求</small>
          </div>
          <dl>
            <div><dt>日期</dt><dd>{{ conversation.extracted_requirements.date || '待补充' }}</dd></div>
            <div><dt>时间</dt><dd>{{ timeRange(conversation.extracted_requirements) }}</dd></div>
            <div><dt>人数</dt><dd>{{ conversation.extracted_requirements.people_count ? `${conversation.extracted_requirements.people_count} 人` : '待补充' }}</dd></div>
            <div><dt>类型</dt><dd>{{ conversation.extracted_requirements.category_name || '不限' }}</dd></div>
            <div><dt>设施</dt><dd>{{ conversation.extracted_requirements.required_facilities.join('、') || '不限' }}</dd></div>
            <div><dt>用途</dt><dd>{{ conversation.extracted_requirements.purpose || '待补充' }}</dd></div>
          </dl>
        </section>

        <section
          v-if="conversation.recommendations.length"
          class="recommendation-section"
        >
          <div class="section-heading">
            <strong>
              {{ conversation.status === 'NO_MATCH' ? '真实部分匹配场地（不完全符合）' : '真实场地推荐' }}
            </strong>
            <small>场地、容量、设施和可用时段均来自数据库</small>
          </div>
          <div class="recommendation-grid">
            <article
              v-for="item in conversation.recommendations"
              :key="item.venue_id"
              :class="{ partial: !item.fully_matched }"
            >
              <div class="recommendation-head">
                <div>
                  <h3>{{ item.venue_name }}</h3>
                  <span>{{ item.category_name }} · {{ item.location }}</span>
                </div>
                <el-tag :type="item.fully_matched ? 'success' : 'warning'">
                  {{ item.fully_matched ? '完全匹配' : '部分匹配' }}
                </el-tag>
              </div>
              <p class="meta">
                可容纳 {{ item.capacity }} 人 · {{ clockFromIso(item.start_at) }}—{{ clockFromIso(item.end_at) }}
              </p>
              <div class="tag-list">
                <el-tag
                  v-for="facility in item.facilities"
                  :key="facility.id"
                  size="small"
                  effect="plain"
                >
                  {{ facility.name }}
                </el-tag>
              </div>
              <ul class="reasons">
                <li v-for="reason in item.match_reasons" :key="reason">{{ reason }}</li>
              </ul>
              <ul v-if="item.mismatches.length" class="mismatches">
                <li v-for="mismatch in item.mismatches" :key="mismatch">{{ mismatch }}</li>
              </ul>
              <el-button
                :type="item.fully_matched ? 'primary' : 'default'"
                :disabled="!item.fully_matched"
                :loading="draftingVenueId === item.venue_id"
                @click="selectVenue(item)"
              >
                {{ item.fully_matched ? '选择此场地生成草稿' : '不完全符合，不能直接选择' }}
              </el-button>
            </article>
          </div>
        </section>

        <section v-if="conversation.pending_draft" class="draft-card">
          <div class="section-heading">
            <strong>待确认预约草稿</strong>
            <el-tag type="warning">尚未创建真实预约</el-tag>
          </div>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="场地">{{ conversation.pending_draft.venue_name }}</el-descriptions-item>
            <el-descriptions-item label="分类">{{ conversation.pending_draft.category_name }}</el-descriptions-item>
            <el-descriptions-item label="位置">{{ conversation.pending_draft.location }}</el-descriptions-item>
            <el-descriptions-item label="人数">{{ conversation.pending_draft.people_count }} 人</el-descriptions-item>
            <el-descriptions-item label="开始时间">{{ formatCampusDateTime(conversation.pending_draft.start_at) }}</el-descriptions-item>
            <el-descriptions-item label="结束时间">{{ formatCampusDateTime(conversation.pending_draft.end_at) }}</el-descriptions-item>
            <el-descriptions-item label="使用目的" :span="2">{{ conversation.pending_draft.purpose }}</el-descriptions-item>
            <el-descriptions-item label="草稿有效期" :span="2">请在 {{ formatCampusDateTime(conversation.pending_draft.expires_at) }} 前确认</el-descriptions-item>
          </el-descriptions>
          <div class="draft-actions">
            <el-button :loading="cancellingDraft" @click="modifyDraft">修改条件</el-button>
            <el-button type="primary" :loading="confirming" @click="confirmReservation">
              确认预约
            </el-button>
          </div>
        </section>

        <el-result
          v-if="confirmedReservation"
          icon="success"
          title="预约提交成功"
          :sub-title="`预约编号 #${confirmedReservation.reservation_id} · 当前状态：待审核 PENDING`"
        >
          <template #extra>
            <el-button @click="router.push('/venues')">继续查看场地</el-button>
            <el-button type="primary" @click="router.push('/my-reservations')">
              查看我的预约
            </el-button>
          </template>
        </el-result>

        <div class="composer">
          <el-input
            ref="inputRef"
            v-model="inputMessage"
            :disabled="sending"
            maxlength="2000"
            placeholder="描述需求，或继续修改日期、时间、人数、设施和用途"
            show-word-limit
            type="textarea"
            :rows="3"
            @keydown.ctrl.enter.prevent="sendMessage"
          />
          <el-button type="primary" :loading="sending" @click="sendMessage">
            发送
          </el-button>
        </div>
      </template>
    </main>
  </section>
</template>

<style scoped>
.assistant-page { display: grid; min-height: 720px; background: #fff; border: 1px solid #e4ebf4; border-radius: 22px; box-shadow: 0 16px 50px rgb(30 64 175 / 8%); grid-template-columns: 260px 1fr; overflow: hidden; }
.history-panel { padding: 22px; background: #f5f8fc; border-right: 1px solid #e4ebf4; }
.history-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.history-heading p { margin: 0 0 5px; color: #0d9488; font-size: 11px; font-weight: 800; letter-spacing: 0.12em; }
.history-heading h1 { margin: 0; color: #16315c; font-size: 25px; }
.history-tip { margin: 14px 0 18px; color: #718096; font-size: 12px; line-height: 1.6; }
.history-item { display: grid; width: 100%; margin-bottom: 8px; padding: 11px; color: #334e70; text-align: left; background: transparent; border: 0; border-radius: 10px; cursor: pointer; gap: 5px; }
.history-item:hover, .history-item.active { background: #e5f2fb; }
.history-item span { color: #8492a6; font-size: 11px; }
.chat-panel { display: flex; min-width: 0; flex-direction: column; padding: 22px; }
.page-error { margin-bottom: 12px; }
.welcome { display: grid; min-height: 600px; place-content: center; justify-items: center; text-align: center; }
.assistant-avatar { display: grid; width: 72px; height: 72px; color: #fff; font-weight: 800; background: linear-gradient(135deg, #165a92, #0f766e); border-radius: 22px; place-items: center; }
.welcome h2 { margin: 20px 0 8px; color: #16315c; }
.welcome p { max-width: 500px; color: #64748b; line-height: 1.7; }
.welcome a { margin-top: 14px; color: #0f5d95; }
.message-list { display: grid; max-height: 360px; padding: 8px 4px 18px; overflow-y: auto; gap: 14px; }
.assistant-empty { padding: 25px; color: #64748b; text-align: center; background: #f5f8fc; border-radius: 14px; }
.message { display: flex; align-items: flex-start; gap: 10px; max-width: 82%; }
.message > span { display: grid; flex: 0 0 auto; width: 32px; height: 32px; color: #fff; font-size: 12px; font-weight: 800; background: #165a92; border-radius: 10px; place-items: center; }
.message.user { justify-self: end; flex-direction: row-reverse; }
.message.user > span { background: #0f766e; }
.message > div { padding: 12px 14px; background: #f3f6fb; border-radius: 4px 14px 14px; }
.message.user > div { background: #e0f2fe; border-radius: 14px 4px 14px 14px; }
.message p { margin: 0; color: #334e70; line-height: 1.65; white-space: pre-wrap; word-break: break-word; }
.message time { display: block; margin-top: 5px; color: #94a3b8; font-size: 11px; }
.requirements-card, .recommendation-section, .draft-card { margin-top: 12px; padding: 18px; background: #f8fafc; border: 1px solid #e4ebf4; border-radius: 16px; }
.section-heading { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.section-heading strong { color: #16315c; }
.section-heading small { color: #8492a6; }
.requirements-card dl { display: grid; margin: 0; grid-template-columns: repeat(3, 1fr); gap: 9px; }
.requirements-card dl div { padding: 9px 11px; background: #fff; border-radius: 9px; }
.requirements-card dt { margin-bottom: 3px; color: #8492a6; font-size: 11px; }
.requirements-card dd { margin: 0; color: #274266; font-weight: 700; }
.recommendation-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
.recommendation-grid article { display: grid; padding: 16px; background: #fff; border: 1px solid #dce8f3; border-radius: 14px; gap: 10px; }
.recommendation-grid article.partial { border-color: #f3d19a; background: #fffbf2; }
.recommendation-head { display: flex; justify-content: space-between; gap: 10px; }
.recommendation-head h3 { margin: 0 0 4px; color: #16315c; font-size: 17px; }
.recommendation-head span, .meta { color: #64748b; font-size: 13px; }
.meta { margin: 0; }
.tag-list { display: flex; flex-wrap: wrap; gap: 5px; }
.reasons, .mismatches { margin: 0; padding-left: 18px; color: #475569; font-size: 13px; line-height: 1.65; }
.mismatches { color: #b45309; }
.draft-actions { display: flex; justify-content: flex-end; margin-top: 14px; gap: 8px; }
.composer { display: grid; align-items: end; margin-top: auto; padding-top: 16px; grid-template-columns: 1fr auto; gap: 10px; }
@media (max-width: 860px) { .assistant-page { grid-template-columns: 1fr; } .history-panel { border-right: 0; border-bottom: 1px solid #e4ebf4; } .recommendation-grid, .requirements-card dl { grid-template-columns: 1fr; } }
</style>

