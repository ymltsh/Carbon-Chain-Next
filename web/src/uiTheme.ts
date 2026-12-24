// Single UI framework and visual system. The semantic surface tokens below
// are also exposed to native controls in style.css; both surfaces share it.
// AstrBot v4.29.4 visual reference; independent CCN semantic mapping.
import {createVuetify} from 'vuetify'
import {
 VApp,VBtn,VCard,VCardTitle,VCardText,VCardActions,VIcon,VList,VListItem,VListItemTitle,VListSubheader,
 VDivider,VChip,VAlert,VAvatar,VTextField,VTextarea,VSelect,VSwitch,VForm,VTabs,VTab,VSpacer,VProgressCircular
} from 'vuetify/components'
import {aliases,mdi} from 'vuetify/iconsets/mdi-svg'
import 'vuetify/styles'

export const semantic = {
 ccnLight:{canvas:'#ffffff',chrome:'#fdfcfc',surface:'#ffffff',paper:'#ffffff',panel:'#ededee',text:'#1b1c1d',muted:'#62666b',line:'#d0d0d0','line-soft':'#e1e1e1','row-divider':'#ededed','control-line':'#787878',primary:'#3c96ca','primary-text':'#10232e',link:'#216b97',selected:'#e7f2f8','selected-ink':'#206b96',accent:'#92550c','accent-surface':'#fff8e1',danger:'#a92826','danger-surface':'#f9e4e4',success:'#187642',focus:'#246e9a',overlay:'#12121280'},
 ccnDark:{canvas:'#1a1a1a',chrome:'#242424',surface:'#242424',paper:'#1a1a1a',panel:'#2d2e30',text:'#e8eaed',muted:'#b8b8b8',line:'#515151','line-soft':'#3a3a3a','row-divider':'#333333','control-line':'#858585',primary:'#5ba4d4','primary-text':'#11232e',link:'#82c4e9',selected:'#2d3c45','selected-ink':'#91c5e6',accent:'#f4c66a','accent-surface':'#3d351a',danger:'#ffb0aa','danger-surface':'#3d2525',success:'#8ed978',focus:'#84c9ea',overlay:'#111111aa'}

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
  VBtn:{rounded:'lg',height:40,elevation:0,variant:'tonal'},
  VList:{bgColor:'transparent',density:'comfortable'},VListItem:{rounded:'lg',minHeight:40,ripple:false},
  VTextField:{variant:'outlined',density:'comfortable',hideDetails:'auto',color:'primary'},
  VTextarea:{variant:'outlined',hideDetails:'auto',color:'primary'},
  VSelect:{variant:'outlined',density:'comfortable',hideDetails:'auto',color:'primary'},
  VChip:{size:'small',variant:'tonal'},VAlert:{variant:'tonal',density:'comfortable'}
 }
})
