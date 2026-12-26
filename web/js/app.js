// 作业批改助手 · 手机浏览器 H5（极简版：上传一张改一张，无班级/花名册）
const { createApp } = Vue

const VERDICT_TEXT = {
  correct: '对',
  wrong: '错',
  half: '半对',
  pending: '待确认',
  subjective: '主观/评语'
}

const App = {
  data() {
    return {
      view: 'home', // home | template | grade
      toast: '',

      // home
      templates: [],
      records: [],
      lanIps: [],
      confirmMsg: '',
      deleteTarget: null,

      // template
      tplForm: { id: null, title: '', question_type: '客观', requirements: '', answers: [{ no: 1, text: '' }], grading_rules: '' },
      tplReferenceFile: null,
      questionTypes: [
        { value: '客观', label: '客观（判对错，需填标准答案）' },
        { value: '主观', label: '主观（评语，如造句/阅读）' },
        { value: '混合', label: '混合' },
        { value: '作文', label: '作文批改（分维度评语，无需答案）' }
      ],

      // grade（单张批改）
      gradeTemplates: [],
      gradeTemplateId: null,
      photo: null, // { file, url }
      grading: false,
      recordId: null,
      questions: [],
      extraRules: [],
      ruleText: ''
    }
  },

  computed: {
    title() {
      return { home: '作业批改助手', template: '新建批改模板', grade: '拍照批改' }[this.view]
    },
    verdictText() {
      return (v) => VERDICT_TEXT[v] || v
    }
  },

  mounted() {
    this.loadHome()
  },

  methods: {
    go(view) {
      this.view = view
      if (view === 'grade') this.loadGrade()
      if (view === 'home') this.loadHome()
    },

    sleep(ms) {
      return new Promise((r) => setTimeout(r, ms))
    },

    async loadHome() {
      try {
        const [templates, records, lanIps] = await Promise.all([API.templates.list(), API.records(), API.lanIps()])
        this.templates = templates
        this.records = records
        this.lanIps = lanIps || []
      } catch (e) {
        this.toast = e.message
      }
    },

    // ---------- 模板 ----------
    newTemplate() {
      this.tplForm = { id: null, title: '', question_type: '客观', requirements: '', answers: [{ no: 1, text: '' }], grading_rules: '' }
      this.tplReferenceFile = null
      this.view = 'template'
    },

    addAnswer() {
      this.tplForm.answers.push({ no: this.tplForm.answers.length + 1, text: '' })
    },

    removeAnswer(i) {
      this.tplForm.answers.splice(i, 1)
      this.tplForm.answers.forEach((a, idx) => (a.no = idx + 1))
    },

    onReferenceFile(e) {
      this.tplReferenceFile = e.target.files[0] || null
    },

    async saveTemplate() {
      const tpl = {
        id: this.tplForm.id,
        title: this.tplForm.title.trim(),
        question_type: this.tplForm.question_type,
        requirements: this.tplForm.requirements.trim(),
        answers: this.tplForm.answers.filter((a) => a.text.trim()).map((a) => ({ no: a.no, text: a.text.trim() })),
        grading_rules: this.tplForm.grading_rules.trim()
      }
      if (!tpl.title) return (this.toast = '请填写作业标题')
      if (tpl.question_type === '作文' && !tpl.requirements) return (this.toast = '作文批改请填写作文题目/写作要求')
      try {
        const r = await API.templates.save(tpl)
        if (this.tplReferenceFile) await API.templates.uploadReference(r.id, this.tplReferenceFile)
        this.toast = '模板已保存'
        this.go('home')
      } catch (e) {
        this.toast = e.message
      }
    },

    // 自定义确认弹窗（不依赖 window.confirm，兼容所有手机浏览器）
    askDelete(t) {
      this.deleteTarget = t
      this.confirmMsg = '确定删除模板「' + t.title + '」？删除后不可恢复。'
    },

    cancelConfirm() {
      this.confirmMsg = ''
      this.deleteTarget = null
    },

    async doDelete() {
      const t = this.deleteTarget
      this.cancelConfirm()
      if (!t) return
      try {
        await API.templates.remove(t.id)
        this.toast = '模板已删除'
        this.loadHome()
      } catch (e) {
        this.toast = e.message
      }
    },

    // ---------- 单张批改 ----------
    async loadGrade() {
      try {
        this.gradeTemplates = await API.templates.list()
        this.gradeTemplateId = this.gradeTemplateId || (this.gradeTemplates[0] && this.gradeTemplates[0].id) || null
      } catch (e) {
        this.toast = e.message
      }
    },

    triggerCamera() {
      this.$refs.photoInput.click()
    },

    onPhoto(e) {
      const f = (e.target.files || [])[0]
      e.target.value = '' // 允许重拍同一张
      if (!f) return
      if (this.photo) URL.revokeObjectURL(this.photo.url)
      this.photo = { file: f, url: URL.createObjectURL(f) }
    },

    removePhoto() {
      if (this.photo) URL.revokeObjectURL(this.photo.url)
      this.photo = null
    },

    // 轮询批改结果：提交后每 3 秒查一次，直到完成（异步模式，不怕长请求断连）
    async pollRecord(id, timeoutSec = 300) {
      const start = Date.now()
      while (Date.now() - start < timeoutSec * 1000) {
        await this.sleep(3000)
        try {
          const rec = await API.recordGet(id)
          if (rec.status === 'done') return rec
          if (rec.status === 'failed') throw new Error('批改失败：' + (rec.error || '未知错误'))
        } catch (e) {
          if (e.message && e.message.indexOf('批改失败') === 0) throw e
          // 网络抖动（Failed to fetch 等）忽略，继续轮询
        }
      }
      throw new Error('批改超时，请重试')
    },

    async startGrade() {
      if (!this.gradeTemplateId) return (this.toast = '请先在工作台创建批改模板')
      if (!this.photo) return (this.toast = '请先拍照或选择照片')
      this.grading = true
      try {
        const blob = await compressImage(this.photo.file)
        const d = await API.grade(this.gradeTemplateId, blob, this.extraRules)
        this.recordId = d.id
        this.questions = []
        const rec = await this.pollRecord(d.id)
        this.questions = rec.questions || []
        if (!this.questions.length) this.toast = '这张没有识别出题目，请拍清楚些重试'
        this.$nextTick(() => this.renderAnnotated())
      } catch (e) {
        this.toast = e.message
      } finally {
        this.grading = false
      }
    },

    // 把批改结果画到照片上：红圈圈错字（旁标正确字）+ 绿色波浪线好句
    // 坐标约定：所有 box 均为整页图片的归一化坐标（0~1000），直接按比例换算
    renderAnnotated() {
      if (!this.photo || !this.questions.length) return
      const canvas = this.$refs.gradeCanvas
      if (!canvas) return
      const img = new Image()
      img.onload = () => {
        canvas.width = img.width
        canvas.height = img.height
        const ctx = canvas.getContext('2d')
        ctx.drawImage(img, 0, 0)
        const W = img.width
        const H = img.height
        const lw = Math.max(2, Math.round(W / 900))
        for (const q of this.questions) {
          // 错别字：红圈 + 正确字
          for (const wc of q.wrongChars || []) {
            const b = wc.box || { x: 0, y: 0, w: 120, h: 120 }
            const x = (b.x / 1000) * W
            const y = (b.y / 1000) * H
            const w = Math.max((b.w / 1000) * W, 16)
            const h = Math.max((b.h / 1000) * H, 16)
            ctx.strokeStyle = '#d32f2f'
            ctx.lineWidth = lw
            ctx.beginPath()
            ctx.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, 0, 0, Math.PI * 2)
            ctx.stroke()
            if (wc.correct) {
              const fs = Math.max(16, Math.round(h * 0.85))
              ctx.fillStyle = '#d32f2f'
              ctx.font = `bold ${fs}px "Microsoft YaHei", sans-serif`
              const ty = y - lw > fs ? y - lw : y + h + fs + lw
              ctx.fillText(wc.correct, x, ty)
            }
          }
          // 好句：绿色波浪线（画在句子下方）
          for (const gs of q.goodSentences || []) {
            const b = gs.box || { x: 0, y: 0, w: 1000, h: 100 }
            const x = (b.x / 1000) * W
            const y = (b.y / 1000) * H
            const w = (b.w / 1000) * W
            const h = (b.h / 1000) * H
            const baseY = y + h * 0.95
            ctx.strokeStyle = '#2e7d32'
            ctx.lineWidth = lw
            ctx.beginPath()
            const segs = 12
            const amp = Math.max(3, h * 0.12)
            for (let i = 0; i <= segs; i++) {
              const px = x + (w * i) / segs
              const py = baseY + Math.sin(i * Math.PI) * amp
              if (i === 0) ctx.moveTo(px, py)
              else ctx.lineTo(px, py)
            }
            ctx.stroke()
          }
        }
      }
      img.src = this.photo.url
    },

    saveAnnotated() {
      const canvas = this.$refs.gradeCanvas
      if (!canvas) return
      canvas.toBlob((blob) => {
        if (!blob) return
        const a = document.createElement('a')
        a.href = URL.createObjectURL(blob)
        a.download = '批改图-' + Date.now() + '.jpg'
        document.body.appendChild(a)
        a.click()
        a.remove()
      }, 'image/jpeg', 0.9)
    },

    async setVerdict(i, verdict) {
      this.questions[i].verdict = verdict
      try {
        await API.recordPatch(this.recordId, this.questions, this.extraRules)
      } catch (e) {
        this.toast = e.message
      }
    },

    async submitRule() {
      const rule = this.ruleText.trim()
      if (!rule) return
      this.ruleText = ''
      this.extraRules.push(rule)
      if (!this.photo) return
      this.grading = true
      try {
        const blob = await compressImage(this.photo.file)
        const d = await API.grade(this.gradeTemplateId, blob, this.extraRules)
        this.recordId = d.id
        this.questions = []
        const rec = await this.pollRecord(d.id)
        this.questions = rec.questions || []
        this.toast = '已按追加要求重新批改'
        this.$nextTick(() => this.renderAnnotated())
      } catch (e) {
        this.toast = e.message
      } finally {
        this.grading = false
      }
    },

    nextOne() {
      this.removePhoto()
      this.recordId = null
      this.questions = []
      this.extraRules = []
      this.ruleText = ''
    }
  },

  template: `
<div>
  <div class="topbar">
    <span v-if="view !== 'home'" class="back" @click="go('home')">‹ 返回</span>
    <span v-else></span>
    <span>{{ title }}</span>
    <span></span>
  </div>

  <!-- ============ 工作台 ============ -->
  <template v-if="view === 'home'">
    <div class="card" v-if="lanIps.length">
      <div class="title">📱 手机访问地址（手机连同一 WiFi）</div>
      <div class="hint" v-for="ip in lanIps" :key="ip" style="font-size:15px;color:#2f5cc0;font-weight:bold">http://{{ ip }}:8000</div>
      <div class="hint" style="margin-top:6px">手机打不开就换下一个试；都不行说明手机和电脑不在同一网络</div>
    </div>

    <div class="card">
      <div class="title">批改模板（{{ templates.length }}）</div>
      <div class="item" v-for="t in templates" :key="t.id">
        <div class="row" style="margin:0">
          <span style="flex:1">
            {{ t.title }}
            <span class="pill" :class="t.question_type === '作文' ? 'subjective' : 'pending'" style="margin-left:6px">{{ t.question_type }}</span>
          </span>
          <span class="hint" style="flex:0 0 auto" @click="askDelete(t)">删除</span>
        </div>
      </div>
      <button class="btn primary" @click="newTemplate">＋ 新建批改模板</button>
    </div>

    <div class="card">
      <div class="title">开始批改</div>
      <button class="btn primary" @click="go('grade')">📷 拍照 / 上传一张作业 → 立即批改</button>
    </div>

    <div class="card" v-if="records.length">
      <div class="title">最近批改（{{ records.length }}）</div>
      <div class="item" v-for="r in records" :key="r.id">
        <div>{{ r.template_title || '（模板已删除）' }}</div>
        <div class="hint">
          {{ r.created_at }} ·
          对 {{ r.questions.filter(q => q.verdict === 'correct').length }}
          / 错 {{ r.questions.filter(q => q.verdict === 'wrong').length }}
          / 待确认 {{ r.questions.filter(q => q.verdict === 'pending').length }}
          / 评语 {{ r.questions.filter(q => q.verdict === 'subjective').length }}
        </div>
      </div>
    </div>
  </template>

  <!-- ============ 建模板 ============ -->
  <template v-if="view === 'template'">
    <div class="card">
      <div class="title">作业信息</div>
      <input type="text" placeholder="作业标题，如：第5课看拼音写词语 / 作文《我的妈妈》" v-model="tplForm.title" />
      <select v-model="tplForm.question_type">
        <option v-for="qt in questionTypes" :key="qt.value" :value="qt.value">{{ qt.label }}</option>
      </select>
      <div class="title" style="margin-top:10px">作业要求 / 作文题目（作文必填）</div>
      <textarea placeholder="例：以《我的妈妈》为题，写一件让你感动的事，300字左右，注意分段。" v-model="tplForm.requirements"></textarea>
    </div>

    <div class="card">
      <div class="title">逐题标准答案（文本）</div>
      <div class="hint">客观题填标准答案；作文/主观题留空即可。</div>
      <div class="row" v-for="(a, i) in tplForm.answers" :key="i" style="margin:4px 0">
        <span style="flex:0 0 32px">{{ a.no }}.</span>
        <input type="text" :placeholder="'第' + a.no + '题标准答案'" v-model="a.text" />
        <span class="hint" style="flex:0 0 44px;text-align:center" @click="removeAnswer(i)">删除</span>
      </div>
      <button class="btn" @click="addAnswer">＋ 添加一题</button>
    </div>

    <div class="card">
      <div class="title">批改要求（提示词）</div>
      <textarea placeholder="例：错别字要圈出并写正确字；好句画波浪线；以鼓励为主…" v-model="tplForm.grading_rules"></textarea>
    </div>

    <div class="card">
      <div class="title">图片答案 / 空白作业参考图（可选）</div>
      <input type="file" accept="image/*" @change="onReferenceFile" />
      <div class="hint">参考图用于题目定位与答案比对</div>
    </div>

    <div class="card">
      <button class="btn primary" @click="saveTemplate">保存模板</button>
    </div>
  </template>

  <!-- ============ 单张批改 ============ -->
  <template v-if="view === 'grade'">
    <div class="card">
      <div class="title">① 选择模板</div>
      <select v-model="gradeTemplateId">
        <option v-for="t in gradeTemplates" :key="t.id" :value="t.id">{{ t.title }}（{{ t.question_type }}）</option>
      </select>
      <div class="hint" v-if="!gradeTemplates.length">还没有模板，先返回工作台创建</div>
    </div>

    <div class="card">
      <div class="title">② 拍照 / 上传一张</div>
      <input ref="photoInput" type="file" accept="image/*" capture="environment" style="display:none" @change="onPhoto" />
      <button class="btn primary" @click="triggerCamera">📷 拍照 / 相册选一张</button>
      <div v-if="photo" style="margin-top:10px;position:relative;display:inline-block">
        <img :src="photo.url" style="max-width:100%;border-radius:8px" />
        <span class="photo-del" style="position:absolute;top:6px;right:6px;background:rgba(0,0,0,.55);color:#fff;border-radius:50%;width:26px;height:26px;line-height:24px;text-align:center" @click="removePhoto">×</span>
      </div>
    </div>

    <div class="card">
      <div class="title">③ 开始批改</div>
      <button class="btn primary" :disabled="grading || !photo" @click="startGrade">开始批改</button>
      <div class="hint" v-if="grading" style="margin-top:8px">AI 正在批改中，页面保持打开即可，完成后自动显示结果（约 30 秒~2 分钟）……</div>
    </div>

    <!-- 批改图：圈错字 + 波浪线好句 -->
    <div class="card" v-if="photo && questions.length">
      <div class="title">批改图（红圈＝错别字并标正字，绿波浪线＝好句）</div>
      <canvas ref="gradeCanvas" style="width:100%;height:auto;border-radius:8px"></canvas>
      <button class="btn primary" @click="saveAnnotated">💾 保存批改图</button>
    </div>

    <!-- 批改结果 -->
    <div class="card" v-for="(q, i) in questions" :key="i">
      <div class="row" style="margin-bottom:6px">
        <b>第 {{ q.question_no }} 题</b>
        <span class="pill" :class="q.verdict">{{ verdictText(q.verdict) }}</span>
        <span class="hint" v-if="q.confidence < 0.7">置信度 {{ (q.confidence * 100).toFixed(0) }}%</span>
      </div>
      <div v-if="q.student_answer">学生答案：{{ q.student_answer }}</div>
      <div v-if="q.standard_answer">标准答案：{{ q.standard_answer }}</div>
      <div class="hint" v-if="q.wrongChars && q.wrongChars.length">
        错字：{{ q.wrongChars.map(w => (w.written || '?') + '→' + (w.correct || '?')).join('、') }}
      </div>
      <div style="color:#2f5cc0;margin-top:4px" v-if="q.comment">评语：{{ q.comment }}</div>
      <div class="actions">
        <button class="btn" @click="setVerdict(i, 'correct')">✓ 对</button>
        <button class="btn" @click="setVerdict(i, 'half')">◐ 半对</button>
        <button class="btn danger" @click="setVerdict(i, 'wrong')">✗ 错</button>
        <button class="btn" @click="setVerdict(i, 'pending')">待确认</button>
      </div>
    </div>

    <div class="card" v-if="recordId">
      <div class="title">中途追加批改要求</div>
      <textarea placeholder="例：错别字旁边必须写正确字；总评要有分数建议…（追加后自动重批这张）" v-model="ruleText"></textarea>
      <button class="btn primary" :disabled="grading" @click="submitRule">追加并重批这张</button>
    </div>

    <div class="card" v-if="recordId">
      <button class="btn" @click="nextOne">📷 再改下一张</button>
    </div>
  </template>

  <!-- 弹窗：提示 / 删除确认 -->
  <div class="modal-mask" v-if="toast || confirmMsg" @click="confirmMsg ? cancelConfirm() : (toast = '')">
    <div class="modal" @click.stop>
      <template v-if="confirmMsg">{{ confirmMsg }}</template>
      <template v-else>{{ toast }}</template>
      <div class="row" v-if="confirmMsg" style="margin-top:12px">
        <button class="btn" @click="cancelConfirm">取消</button>
        <button class="btn danger" @click="doDelete">确认删除</button>
      </div>
      <button v-else class="btn primary" style="margin-top:12px" @click="toast = ''">知道了</button>
    </div>
  </div>
</div>
`
}

createApp(App).mount('#app')
