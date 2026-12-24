import {createApp} from 'vue'
import App from './App.vue'
import {ui,applyThemeTokens} from './uiTheme'
import '@fontsource-variable/outfit'
import '@fontsource-variable/noto-sans'
import './style.css'
import './ui/design.css'
import './ui/shell.css'
import './ui/mail.css'
applyThemeTokens(false)
createApp(App).use(ui).mount('#app')
