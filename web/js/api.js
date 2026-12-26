// 后端 API 封装：约定返回 { code: 0, data } 或 { code: 1, message }
window.API = {
  async req(method, url, data, isForm) {
    const opt = { method, headers: {} }
    if (isForm) {
      opt.body = data // FormData
    } else if (data !== undefined) {
      opt.headers['Content-Type'] = 'application/json'
      opt.body = JSON.stringify(data)
    }
    const res = await fetch(url, opt)
    let json
    try {
      json = await res.json()
    } catch (e) {
      throw new Error(`服务异常（HTTP ${res.status}），请稍后重试`)
    }
    if (json.code !== 0) throw new Error(json.message || '请求失败')
    return json.data
  },

  templates: {
    list: () => API.req('GET', '/api/templates'),
    save: (tpl) => API.req('POST', '/api/templates', tpl),
    remove: (id) => API.req('DELETE', `/api/templates/${id}`),
    uploadReference: (id, file) => {
      const fd = new FormData()
      fd.append('file', file)
      return API.req('POST', `/api/templates/${id}/reference`, fd, true)
    }
  },

  // 单张批改（上传一张改一张）
  grade: (templateId, file, extraRules) => {
    const fd = new FormData()
    fd.append('template_id', templateId)
    fd.append('file', file, 'page.jpg')
    fd.append('extra_rules', JSON.stringify(extraRules || []))
    return API.req('POST', '/api/grade', fd, true)
  },
  records: () => API.req('GET', '/api/records'),
  recordGet: (id) => API.req('GET', `/api/records/${id}`),
  recordPatch: (id, questions, extraRules) =>
    API.req('PATCH', `/api/records/${id}`, { questions, extra_rules: extraRules || [] }),
  lanIps: () => API.req('GET', '/api/lan-ips')
}

// 前端图片压缩：最长边 maxEdge，JPEG 质量 quality（加快内网上传）
window.compressImage = function (file, maxEdge = 1600, quality = 0.85) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => {
      const scale = Math.min(1, maxEdge / Math.max(img.width, img.height))
      const canvas = document.createElement('canvas')
      canvas.width = Math.round(img.width * scale)
      canvas.height = Math.round(img.height * scale)
      canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height)
      canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('压缩失败'))), 'image/jpeg', quality)
    }
    img.onerror = () => reject(new Error('图片读取失败'))
    img.src = URL.createObjectURL(file)
  })
}
