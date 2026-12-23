import {createApp} from 'vue'
import {createVuetify} from 'vuetify'
import {VBtn} from 'vuetify/components'
import 'vuetify/styles'
import App from './App.vue'
import './style.css'
createApp(App).use(createVuetify({components:{VBtn},theme:false})).mount('#app')
