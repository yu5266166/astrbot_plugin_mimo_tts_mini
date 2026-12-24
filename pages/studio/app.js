'use strict';
const nav = [
  ['studio','语音合成','microphone'], ['settings','插件设置','settings'],
  ['sessions','会话管理','messages'], ['logs','运行日志','list'], ['about','关于插件','info-circle']
];
const copy = value => JSON.parse(JSON.stringify(value));
const route = () => nav.find(n => n[0] === location.hash.slice(1)) || nav[0];
const app = Vue.createApp({
  data: () => ({
    notes:{api_settings:'连接 MiMO 服务',voice_settings:'新会话的起始音色',tts_parameters:'语气、语速与表现细节',
      output_settings:'触发规则、文字与音频格式',voice_polish:'用对话模型添加朗读标签',
      sing_settings:'风格库、演唱润色与自然语言触发',advanced:'采样参数、请求重试与日志'},
    nav, page:route()[0], loaded:false, failure:'', data:{}, draft:{}, voices:[], emotions:[], formats:[],
    busy:false, toast:'', bad:false, text:'', audio:null, voice:'', tuning:{}, read:{}, sing:false, style:'',
    sessions:[], query:'', edit:null, pending:'', logs:[], stats:{}, level:'',
    sliders:{speed:'语速',pitch:'音高'}, effects:{breath:'呼吸声',stress:'重音',laughter:'笑声',pause:'停顿',polish:'语音润色'},
    overrides:{text_enabled:'同步文字',text_async:'先发文字',enable_voice_polish:'语音润色'}
  }),
  computed:{
    title(){ return nav.find(n => n[0]===this.page)[1]; },
    filtered(){ return this.sessions.filter(s => `${s.uid} ${s.umo}`.toLowerCase().includes(this.query.toLowerCase())); },
    changes(){
      return Object.fromEntries(Object.entries(this.draft).filter(([k,v]) =>
        k==='api_key' ? Boolean(v) : JSON.stringify(v)!==JSON.stringify(this.data.config[k])));
    },
    dirty(){ return Object.keys(this.changes).length>0; }
  },
  methods:{
    icon, copy,
    label(value){
      if(value==='auto') return '自动识别';
      const spec=this.field('emotion_override');
      return spec.labels?.[spec.options.indexOf(value)] ?? value;
    },
    defaultText(spec){
      const value=spec.default;
      if(spec.type==='bool') return value?'开启':'关闭';
      const display=v=>spec.labels?.[spec.options?.indexOf(v)] ?? (v===''?'留空':v);
      return Array.isArray(value)?value.map(display).join('、'):display(value);
    },
    field(k){ return this.data.schema.tts_parameters.items[k]; },
    notify(text,bad=false){
      clearTimeout(this.timer);
      this.bad=bad; this.toast=text;
      this.timer=setTimeout(()=>{this.toast='';},bad?6000:2600);
    },
    async request(path,body,params){
      const api=window.AstrBotPluginPage;
      const result=body ? await api.apiPost(path,copy(body)) : await api.apiGet(path,params);
      if(!result || result.status==='error' || result.error) throw Error(result?.message || result?.error || '请求失败');
      return result;
    },
    async init(){
      this.failure='';
      try {
        const api=window.AstrBotPluginPage;
        if(!api) throw Error('请从 AstrBot 管理面板打开插件页。');
        await api.ready();
        this.unsubscribe?.();
        this.unsubscribe=api.onContext(ctx=>document.documentElement.classList.toggle('dark',!!ctx.isDark));
        const [cfg,constants]=await Promise.all([this.request('config'),this.request('constants')]);
        this.voices=constants.voices; this.emotions=constants.emotions; this.formats=constants.formats;
        this.data=cfg; this.discard(); this.reset(); this.loaded=true;
        await this.refresh();
      } catch(e){ this.failure=e.message; }
    },
    discard(){ this.draft={...copy(this.data.config),api_key:''}; },
    reset(){
      const c=this.data.config;
      this.voice=this.sing && this.voices.some(v=>v.id===c.sing_voice) ? c.sing_voice : c.default_voice;
      this.tuning={speed:c.default_speed,pitch:c.default_pitch};
      this.read={emotion:c.emotion_override,dialect:'',volume:'',breath:c.breath_enabled,stress:c.stress_enabled,
                 laughter:c.laughter_enabled,pause:c.pause_enabled,polish:c.enable_voice_polish};
      this.style='';
    },
    switchMode(sing){ if(sing!==this.sing){this.sing=sing;this.reset();} },
    async synthesize(){
      if(this.busy || !this.text.trim()) return;
      this.busy=true; this.audio=null;
      try {
        const options=this.sing ? {sing:true,sing_style:this.style} : this.read;
        const {audio,format}=await this.request('tts',{text:this.text,voice:this.voice,...this.tuning,...options});
        if(!audio || !format) throw Error('未收到音频');
        this.audio={src:`data:audio/${format==='mp3'?'mpeg':format};base64,${audio}`,format};
        this.notify('合成完成');
      } catch(e){ this.notify(e.message,true); } finally { this.busy=false; }
    },
    async save(){
      if(this.busy || !this.dirty) return;
      if(this.draft.min_text_length>=this.draft.max_text_length) return this.notify('最大文本长度必须大于最小文本长度',true);
      this.busy=true;
      try {
        await this.request('config/update',this.changes);
        this.draft.api_key='';
        this.data=await this.request('config'); this.discard(); this.reset();
        this.notify('设置已保存');
      } catch(e){ this.notify(e.message,true); } finally { this.busy=false; }
    },
    async refresh(){
      if(!this.loaded) return;
      try {
        if(this.page==='sessions') this.sessions=(await this.request('sessions')).sessions;
        if(this.page==='logs'){
          const level=this.level;
          const [entries,stats]=await Promise.all([this.request('logs',null,{level,limit:300}),this.request('logs/stats')]);
          if(level===this.level){this.logs=entries.logs; this.stats=stats;}
        }
      } catch(e){ this.notify(e.message,true); }
    },
    async changeSession(action){
      if(this.busy) return;
      if(action!=='update' && this.pending!==action) return;
      this.busy=true;
      try {
        const {uid,settings,format}=this.edit;
        await this.request('sessions/'+action,action==='update'?{uid,settings,format}:{uid});
        this.edit=null; this.pending=''; this.notify('会话配置已更新'); await this.refresh();
      } catch(e){ this.notify(e.message,true); } finally { this.busy=false; }
    }
  },
  mounted(){
    window.addEventListener('hashchange',()=>{ this.pending=''; this.page=route()[0]; window.scrollTo(0,0); this.refresh(); });
    window.addEventListener('beforeunload',e=>{if(this.dirty){e.preventDefault(); e.returnValue='';}});
    this.init();
  }
});
app.component('number-field',{
  props:['modelValue','bounds','id'], emits:['update:modelValue'],
  template:`<span class="slider"><input type="range" v-bind="bounds" :value="modelValue" @input="$emit('update:modelValue', $event.target.valueAsNumber)">
    <input type="number" required :id="id" v-bind="bounds" :value="modelValue" @input="$emit('update:modelValue', $event.target.value===''?'':$event.target.valueAsNumber)"></span>`
});
// AstrBot 在页面末尾注入桥接脚本，等它加载后再挂载。
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',()=>app.mount('#app'),{once:true});
else app.mount('#app');
