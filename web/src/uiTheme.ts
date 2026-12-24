// Single UI framework and visual system. The semantic surface tokens below
// are also exposed to native controls in style.css; both surfaces share it.
// StyleKit Corporate Clean v1.0.0 (light); dark is CCN's semantic mapping.
import {createVuetify} from 'vuetify'
import {
 VApp,VBtn,VCard,VCardTitle,VCardText,VCardActions,VIcon,VList,VListItem,VListItemTitle,VListSubheader,
 VDivider,VChip,VAlert,VAvatar,VTextField,VTextarea,VSelect,VSwitch,VForm,VTabs,VTab,VSpacer,VProgressCircular
} from 'vuetify/components'
import {aliases,mdi} from 'vuetify/iconsets/mdi-svg'
import 'vuetify/styles'

export const semantic = {
 ccnLight:{canvas:'#f8fafc',surface:'#ffffff',paper:'#ffffff',panel:'#f1f5f9',text:'#0f172a',muted:'#607088',line:'#d1d5db','line-soft':'#e5e7eb','control-line':'#76869b',primary:'#1e40af','primary-text':'#ffffff',selected:'#eff6ff','selected-ink':'#1e40af',accent:'#92400e','accent-surface':'#fff7ed',danger:'#b91c1c','danger-surface':'#fef2f2',success:'#047857',focus:'#3b82f6',overlay:'#10182885','reader-shadow':'none'},
 ccnDark:{canvas:'#131922',surface:'#1c2532',paper:'#1c2532',panel:'#27364d',text:'#e7edf6',muted:'#a4b1c3',line:'#53647a','line-soft':'#344052','control-line':'#8593a9',primary:'#93b4ff','primary-text':'#13275a',selected:'#27364d','selected-ink':'#cadbff',accent:'#f4ca86','accent-surface':'#352c22',danger:'#ffb4ab','danger-surface':'#40282b',success:'#6ee7b7',focus:'#93b4ff',overlay:'#08090baa','reader-shadow':'none'}
} as const
type Palette = typeof semantic[keyof typeof semantic]
function colors(t:Palette){
 return {background:t.canvas,surface:t.surface,'surface-variant':t.selected,'on-surface-variant':t['selected-ink'],primary:t.primary,'on-primary':t['primary-text'],secondary:t.muted,'on-background':t.text,'on-surface':t.text,success:t.success,warning:t.accent,error:t.danger,muted:t.muted,line:t['line-soft'],control:t['control-line'],selected:t.selected,'selected-ink':t['selected-ink'],focus:t.focus}
}
// Source of truth for both Vuetify's runtime and native semantic controls.
export function applyThemeTokens(dark:boolean){
 const root=document.documentElement
 root.dataset.theme=dark?'dark':'light'
 for(const [name,value] of Object.entries(semantic[dark?'ccnDark':'ccnLight']))root.style.setProperty('--'+name,value)
}

export const ui = createVuetify({
 components:{VApp,VBtn,VCard,VCardTitle,VCardText,VCardActions,VIcon,VList,VListItem,VListItemTitle,VListSubheader,VDivider,VChip,VAlert,VAvatar,VTextField,VTextarea,VSelect,VSwitch,VForm,VTabs,VTab,VSpacer,VProgressCircular},
 icons:{defaultSet:'mdi',aliases,sets:{mdi}},
 theme:{defaultTheme:'ccnLight',themes:{
  ccnLight:{dark:false,colors:colors(semantic.ccnLight)},
  ccnDark:{dark:true,colors:colors(semantic.ccnDark)}
 }},
 defaults:{
  VCard:{elevation:0,rounded:'lg'},
  VBtn:{rounded:'lg',height:44,elevation:0},
  VList:{bgColor:'transparent',density:'comfortable'},VListItem:{rounded:'lg',minHeight:44},
  VTextField:{variant:'outlined',density:'comfortable',hideDetails:'auto',color:'primary'},
  VTextarea:{variant:'outlined',hideDetails:'auto',color:'primary'},
  VSelect:{variant:'outlined',density:'comfortable',hideDetails:'auto',color:'primary'},
  VChip:{size:'small',variant:'tonal'},VAlert:{variant:'tonal',density:'comfortable'}
 }
})
