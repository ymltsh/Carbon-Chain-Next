import {createApp} from 'vue'
import App from './App.vue'
import {ui,applyThemeTokens} from './uiTheme'
import './style.css'
applyThemeTokens(false)
createApp(App).use(ui).mount('#app')
