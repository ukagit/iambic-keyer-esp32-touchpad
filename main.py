try:
    from time import ticks_diff, ticks_add
except ImportError:
    def ticks_diff(a, b):
        return a - b

    def ticks_add(a, b):
        return a + b

MORSE = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/?.,=",
    (".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- "
     ".--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. "
     "----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----. "
     "-..-. ..--.. .-.-.- --..-- -...-").split()))


class Player:
    def __init__(self,key,wpm=18):
        self.key=key
        self.local=wpm
        self.stop()

    def stop(self):
        if getattr(self,"down",False):
            self.key(False)
        self.down=self.busy=False
        self.queue=[]
        self.pattern=""
        self.deadline=None

    def cycle(self,now):
        if self.deadline is not None and ticks_diff(now, self.deadline) < 0:
            return
        if self.down:
            self.key(False)
            self.down = False
            self.deadline = ticks_add(now, self.unit * (1 if self.pattern else 3))
            return
        if not self.pattern:
            if not self.queue:
                if self.busy:
                    self.busy = False

                self.deadline = None
                return
            c = self.queue.pop(0)

            if c == ' ':
                if self.busy:
                    self.deadline = ticks_add(now, 4 * self.unit)
                return
            self.pattern = MORSE[c]
            self.unit = round(1200 / self.local)
            if not self.busy:
                self.busy = True

        self.down = True
        self.key(True)
        self.deadline = ticks_add(now, self.unit * (3 if self.pattern[0] == '-' else 1))
        self.pattern = self.pattern[1:]

# DL2DBG 0.976 alphabet, plus automatic character and word boundaries.
DECODE = {pattern: letter for letter, pattern in MORSE.items()}
DECODE.update({'-....-':'-', '.--.-.':'@', '-.-.-':'KA', '.-.-.':'AR', '...-.-':'SK'})

class PaddleDecoder:
    def __init__(self, unit, emit):
        self.verbose = False
        self.emit = emit
        self.unit = unit
        self.letter_ms = round(1.9 * unit)
        self.word_ms = round(4.9 * unit)
        self.last = None
        self.pattern = ''

    def begin(self, now, symbol):
        self.poll(now)
        self.last = None
        if len(self.pattern) < 7:
            self.pattern += symbol

    def end(self, now):
        self.last = now
        self.letter_ms = round(1.9 * self.unit)
        self.word_ms = round(4.9 * self.unit)

    def poll(self, now):
        if self.last is None:
            return
        gap = ticks_diff(now, self.last)
        if gap >= self.letter_ms and self.pattern:
            self.emit(DECODE.get(self.pattern, '(' + self.pattern + '&)' if self.verbose else '&'))
            self.pattern = ''
        if gap >= self.word_ms:
            self.emit(' ')
            self.last = None

def pause_unit(timing):
    return max(1200 / timing.wpm_t, timing.pdit_time())

def sync_speed(player, timing, decoder):
    target = player.local
    if target == timing.wpm_t:
        return False
    timing.set_wpm(target)
    decoder.unit = pause_unit(timing)
    return True

class LocalSpeed:
    """GPIO14 cycles through CQ, WPM and normal operation."""
    def __init__(self, memories=()):
        self.texts = [x.strip().upper() for x in memories if isinstance(x,str) and x.strip()]
        self.index = 0
        self.cq = self.launch = False
        self.released = None
        self.edit = self.block = self.held = False
        self.raw = self.stable = self.armed = False
        self.since = 0

    def update(self, now, touch, dit, dah, idle, player):
        if touch != self.raw:
            self.raw = touch
            self.since = now
        allowed = idle and not player.busy
        if not allowed:
            self.armed = False
        if (self.edit or self.cq) and (ticks_diff(now,self.last) >= 10000):
            self.cq = self.edit = self.launch = False
            self.block = dit or dah
        if self.raw != self.stable and ticks_diff(now,self.since) >= 30:
            self.stable = self.raw
            if self.stable:
                self.armed = allowed and not (dit or dah)
            elif self.armed and allowed and not (dit or dah):
                if self.edit:
                    self.edit = False
                elif self.cq or not self.texts:
                    self.cq = False
                    self.edit = True
                else:
                    self.cq = True
                self.launch = False
                self.last = now
                self.armed = False
        if self.cq:
            if dit or dah:
                self.released = None
                if not self.held:
                    self.last = now
                    if dah and not dit:
                        self.index = (self.index + 1) % len(self.texts)
                    self.launch = dit and not dah
                if dah:
                    self.launch = False
            elif self.launch:
                if self.released is None:
                    self.released = now
                elif ticks_diff(now,self.released) >= 35:
                    self.cq = self.launch = False
                    player.queue = list(self.preview())
        if self.edit and (dit or dah) and not self.held:
            self.last = now
            player.local = max(10,min(50,player.local + int(dah) - int(dit)))
        self.held = dit or dah
        if not self.held:
            self.block = False
        return self.cq or self.edit or self.block

    def preview(self):
        return ''.join(c if c in MORSE or c == ' ' else '?' for c in self.texts[self.index])

class ModeCommand:
    """Local GPIO27 command menu. No changes to the saved configuration."""
    def __init__(self, pad, player, ticker, sound=None, timing=None):
        self.tx = TxGate(None)
        self.tune = self.carrier = self.tune_ready = False
        self.audible = True
        self.feedback = False
        self.timing = timing
        self.sound = sound
        self.adjust = self.query = self.held = False
        self.until = None
        self.pad, self.player, self.ticker = pad, player, ticker
        self.raw = self.stable = self.armed = self.active = False
        self.since = self.last = 0
        self.label = ''

    def overview(self):
        r = round(self.timing.get_ratio()*10)
        return ('%s W%d %s' % ('B' if self.pad.iambic_mode==16 else 'A', self.player.local,self.tx.status()),
                'F%d V%d O%d D%d' % (self.sound.tonfreq(),self.sound.cwvolum//200,int(self.audible),int(self.pad.decoder.verbose)),
                'L%d R%d.%d' % (self.timing.get_weighting(),r//10,r%10))

    def frequency(self, now, dit, dah):
        if self.until is not None and ticks_diff(now,self.until) >= 0:
            self.sound.tone(False)
            self.until = None
        if not self.adjust:
            return False
        if (dit or dah) and not self.held and dit != dah:
            self.last = now
            step = 1 if dah else -1
            duration = 120
            if self.adjust == 'W':
                self.player.local = max(10,min(50,self.player.local + step))
                sync_speed(self.player,self.timing,self.pad.decoder)
                self.label = 'W %d WPM' % self.player.local
                duration = round(self.timing.dit_time())
            elif self.adjust == 'R':
                tenths = max(13,min(60,round(self.timing.get_ratio()*10)+step))
                self.timing.set_ratio(tenths/10)
                self.pad.decoder.unit = pause_unit(self.timing)
                self.label = 'R %d.%d' % (tenths//10,tenths%10)
                duration = round(self.timing.dit_time() * (self.timing.get_ratio() if dah else 1))
            elif self.adjust == 'L':
                value = min(90, max(10, self.timing.get_weighting() + step))
                self.timing.set_weighting(value)
                self.pad.decoder.unit = pause_unit(self.timing)
                self.label = 'L %d%%' % value
                duration = round(self.timing.dit_time() * (self.timing.get_ratio() if dah else 1))
            elif self.adjust == 'V':
                level = max(0,min(30,self.sound.cwvolum // 200 + step))
                self.sound.volume(level * 200)
                self.label = 'V %d/30' % level
            else:
                hz = max(200,min(1500,self.sound.tonfreq() + 10 * step))
                self.sound.set_tonfreq(hz)
                self.label = 'F %d Hz' % hz
            self.ticker.dirty = True
            self.sound.tone(True)
            self.until = ticks_add(now, duration)
        self.held = dit or dah
        return True

    def tune_step(self,now,dit,dah,cancel):
        if not self.tune:
            return False
        if cancel or not self.tx.enabled or (self.carrier and ticks_diff(now,self.until_tx)>=0):
            self.close()
            return True
        if dit:
            self.tx.drive(False)
            self.sound.tone(False)
            self.carrier = self.tune_ready = False
            self.label = 'T OFF DAH=start'
            self.ticker.dirty = True
        elif not dah:
            self.tune_ready = True
        elif self.tune_ready and not self.carrier:
            self.until_tx = ticks_add(now,5000)
            self.carrier = True
            self.label = 'T ON DIT=stop'
            self.ticker.dirty = True
            self.sound.tone(True)
        return True

    def close(self):
        if self.tune:
            self.tx.drive(False)
            self.sound.tone(False)
            self.tune = self.carrier = self.tune_ready = False
        if self.until is not None:
            self.sound.tone(False)
            self.until = None
        self.adjust = self.query = self.held = False
        self.feedback = True
        self.active = False
        self.label = ''
        self.ticker.dirty = True
        self.pad.decoder.pattern = ''
        self.pad.decoder.last = None

    def update(self, now, touch, free):
        if self.active and (ticks_diff(now,self.last)>=10000):
            self.close()
        allowed = free and not self.player.busy and not self.player.queue
        if not allowed:
            self.armed = False
        if self.raw != touch:
            self.raw = touch
            self.since = now
        if self.stable == self.raw or ticks_diff(now,self.since)<30:
            return
        self.stable = self.raw
        if self.stable:
            self.armed = allowed
        elif self.armed and allowed:
            self.armed = False
            if self.active:
                self.close()
            else:
                self.active = True
                self.label = 'ABMFVLRWHOD/SITX'
                self.last = now
                self.pad.decoder.last = None
                self.ticker.dirty = True

    def emit(self, text):
        if not self.active:
            self.ticker.emit(text)
            return
        if text == ' ':
            return
        if text == '?':
            self.query = True
            self.label = '? M F V L R W OD'
            self.ticker.dirty = True
            return
        if text == 'S' and not self.query:
            self.close()
            try:
                ok = self.settings.save(dict(wpm=self.player.local,
                    iambic_mode=self.pad.iambic_mode, ratio=self.timing.get_ratio(),
                    weighting=self.timing.get_weighting(), sidetone_freq=self.sound.tonfreq(),
                    sidetone_volume=self.sound.cwvolum//200, sidetone_enable=int(self.audible),
                    decoder_enable=int(self.pad.decoder.verbose)))
            except (OSError,ValueError,TypeError,MemoryError):
                ok = False
            self.label = 'SAVE OK' if ok else 'SAVE ERROR'
            self.player.queue = list('OK' if ok else 'ERR')
            return
        if text == 'I':
            if not self.query:
                if self.tx.enabled:
                    self.tx.disable()
                else:
                    self.tx.enabled=True
            self.close()
            self.label=self.tx.status()
            self.player.queue=list('ON' if self.tx.enabled else 'OFF')
            return
        if text == 'T' and not self.query:
            if self.tx.enabled:
                self.tune=True
                self.label='T OFF DAH=start'
            else:
                self.close()
                self.label='TX OFF'
            self.ticker.dirty=True
            return
        if text == 'W':
            if self.query:
                self.close()
                self.player.queue = list(str(self.player.local))
            else:
                self.adjust = text
            self.label = 'W %d WPM' % self.player.local
            self.ticker.dirty = True
            return
        if text in ('O','D'):
            if text == 'O':
                if not self.query:
                    self.audible = not self.audible
                value = self.audible
            else:
                if not self.query:
                    self.pad.decoder.verbose = not self.pad.decoder.verbose
                value = self.pad.decoder.verbose
            self.close()
            word = 'ON' if value else 'OFF'
            self.label = text + ' ' + word
            self.player.queue = list(word)
            return
        if text == '/' and not self.query:
            self.close()
            self.label = '/'
            return
        if text == 'H' and not self.query:
            self.timing.set_weighting(50)
            self.timing.set_ratio(3.0)
            self.pad.decoder.unit = pause_unit(self.timing)
            self.close()
            self.label = 'L 50%  R 3.0'
            self.player.queue = list('OK')
            return
        if text == 'R':
            tenths = round(self.timing.get_ratio()*10)
            value = '%d.%d' % (tenths//10,tenths%10)
            if self.query:
                self.close()
                self.player.queue = list(value)
            else:
                self.adjust = text
            self.label = 'R ' + value
            self.ticker.dirty = True
            return
        if text == 'L':
            value = self.timing.get_weighting()
            if self.query:
                self.close()
                self.player.queue = list(str(value))
            else:
                self.adjust = text
            self.label = 'L %d%%' % value
            self.ticker.dirty = True
            return
        if text in ('F','V'):
            value = self.sound.tonfreq() if text == 'F' else self.sound.cwvolum // 200
            if self.query:
                self.close()
                self.player.queue = list(str(value))
            else:
                self.adjust = text
            self.label = ('F %d Hz' if text == 'F' else 'V %d/30') % value
            self.ticker.dirty = True
            return
        if self.query and text not in ('M','X'):
            return
        if text == 'X':
            self.close()
            return
        if text in ('A','B','M'):
            if text != 'M':
                self.pad.iambic_mode = 16 if text == 'B' else 0
            mode = 'B' if self.pad.iambic_mode == 16 else 'A'
            self.close()
            self.label = 'IAMBIC ' + mode
            self.player.queue = [mode]
        else:
            self.label = '? M' if text == '?' else 'M A B F V L R X'
            self.ticker.dirty = True

class Settings:
    paths = ('wk_settings_a.json','wk_settings_b.json')
    limits = {'wpm':(10,50),'ratio':(1.3,6),'weighting':(10,90),
              'sidetone_freq':(200,1500),'sidetone_volume':(0,30),
              'sidetone_enable':(0,1),'decoder_enable':(0,1),'iambic_mode':(0,16)}

    def __init__(self,json):
        self.json=json

    def valid(self,values):
        if not isinstance(values,dict) or len(values)!=len(self.limits):
            return False
        for k in self.limits:
            v=values.get(k)
            lo,hi=self.limits[k]
            if not (isinstance(v,int) or (k=='ratio' and isinstance(v,float))):
                return False
            if not lo<=v<=hi:
                return False
        return values['iambic_mode'] in (0,16)

    def read(self,index):
        try:
            with open(self.paths[index]) as f:
                item=self.json.load(f)
            if isinstance(item,list) and len(item)==2 and type(item[0])==int and item[0]>0 and self.valid(item[1]):
                return item
        except (OSError,ValueError,TypeError):
            pass
        return [0,{}]

    def latest(self):
        a,b=self.read(0),self.read(1)
        return (a,1) if a[0]>b[0] else (b,0)

    def save(self,values):
        if not self.valid(values):
            return False
        previous,index=self.latest()
        if previous[1]==values:
            return True
        item=[previous[0]+1,values]
        with open(self.paths[index],'w') as f:
            self.json.dump(item,f)
        return self.read(index)==item

class TxGate:
    """Active-high optocoupler. The output pin starts low."""
    def __init__(self,pin):
        self.pin=pin
        self.enabled=self.high=False

    def disable(self):
        self.enabled=False
        self.drive(False)

    def drive(self,requested):
        state=bool(self.enabled and requested)
        if state!=self.high:
            self.pin.value(int(state))
            self.high=state

    def status(self):
        return 'TX ON' if self.enabled else 'TX OFF'

import sys, time, machine, ujson, ssd1306
from machine import Pin, TouchPad, PWM
lock = Pin(4, Pin.OUT, value=0)
with open("json_iambic.json") as f:
    cfg = ujson.loads(ujson.load(f))
settings = Settings(ujson)
cfg.update(settings.latest()[0][1])
#
# Copyright (C) 2022 dl2dbg
#
# This program is free software; you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License as published by the Free Software Foundation; either
# version 3 of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program.  If not, see <https://www.gnu.org/licenses/>.

class cw_sound():
    '''
    6.3.2020 simple sound with pwm
    '''

    def __init__(self, pin=22):
        # GPIO welcher als PWM Pin benutzt werden soll
        self.pwm_ton = PWM(Pin(pin))
        # eine Frequenz von 1000hz also 1kHz
        self.freq = 600
        self.Ton_freq_command = 1000
        self.pwm_ton.freq(self.freq)
        self.cwvolum = 300  # 30000 laut
        self.on_off = 1

        self.tone(0)  # init now sound

    def set_tonfreq(self, freq):
        self.freq = freq
        self.pwm_ton.freq(self.freq)  ##

    def set2ton(self):
        self.pwm_ton.freq(self.freq)

    def set2cton(self):
        self.pwm_ton.freq(self.Ton_freq_command)

    def tonfreq(self):
        return self.freq

    def tonfreq_command(self):
        return self.Ton_freq_command

    def volume(self, volume):
        pass
        self.cwvolum = volume

    def tone(self, on):
        if self.on_off == 1 or not on:
            if on:
                self.set2ton()
                self.pwm_ton.duty_u16(self.cwvolum)
            else:
                self.pwm_ton.duty_u16(0)

    def tonec(self, on):  # command

        if on:
            self.set2cton()
            self.pwm_ton.duty_u16(self.cwvolum)
        else:
            self.pwm_ton.duty_u16(0)

    def onoff(self, state):
        self.on_off = state


class cw_timing(): # cw timing wird als eigene classe verwaltet, kann daher auch ohne IAMBIC class eingesetzt werden
    def __init__(self, wpm=18,weight = 50,ration = 3):
        self.wpm_t = wpm # wpmt local
        self.weighting_t = weight
        self.ratio_t = ration
        self.DOTtime = 60.0 # wird durch calk_dit_time gesetzt
        self.pDOTtime = 60.0 # wird durch calk_dit_time gesetzt
        self.calk_dit_time()

    # timing
    
    def calk_dit_time(self): #aktive
        
        
        #self.DOTtime_norm = 60 / (50 * self.wpm_t)  # sekunden  20 wpm seems to be about 0.1 sec 0.06

        # umrechnung DOTime auf Paris normiert  ration_sign 1/3  weight_sign 50%
        #(dithc, ditlc, dathc, sum) Paris  
        #(10,     28,    12,   50)

        #self.paris_time = DOTtime * (1 / 100 * w * dith + 1 / 100 * (100 - w) * ditl + 1 / 100 * w * dah * r)
        
        self.PARIS = 50
        self.DOTtime_norm =  60.0 / self.wpm_t / self.PARIS * 1000  ## mili sekunden
        
        self.paris_time = self.DOTtime_norm * (1 / 100 * 50 * 10 + 1 / 100 * (100 - 50) * 28 + 1 / 100 * 50 * 12/3 * 3)
        
        
        #calulation of normalized dotime
        self.nDOTtime = self.paris_time / (1 / 100 * self.weighting_t * 10 + 1 / 100 * (100 - self.weighting_t) * 28 + 1 / 100 * self.weighting_t * 12/3 * self.ratio_t)
        
        self.DOTtime  = self.nDOTtime / 50 * (self.weighting_t)
        self.pDOTtime  = self.nDOTtime / 50 * (100-self.weighting_t)
        
        #print(f"DOTtime:{self.DOTtime}, {self.pDOTtime}")
        
       
        return 
    
    def dit_time(self): #aktive
        return self.DOTtime
    
    def pdit_time(self): #pasive
        return  self.pDOTtime
        
    
    def set_wpm(self, wpm):
        self.wpm_t = wpm
        self.calk_dit_time()
        
    def get_ratio(self): 
        return self.ratio_t
    
    def set_ratio(self, ratio):
        self.ratio_t = ratio
        self.calk_dit_time()
        
    def get_weighting(self): 
        return self.weighting_t
        
    
    def set_weighting(self, weighting):
        self.weighting_t = weighting
        self.calk_dit_time()
    
        


class Iambic:
    def __init__(self, tdit, tdah):

        # self.touchdit=TouchPad(Pin(32))
        # self.touchdah=TouchPad(Pin(33))

        self.touchdit = TouchPad(Pin(tdit))
        self.touchdah = TouchPad(Pin(tdah))
        
        self.pin_dit = Pin(0, Pin.IN,Pin.PULL_UP)  # Digitaler Pin für DIT
        self.pin_dah = Pin(2, Pin.IN,Pin.PULL_UP)  # Digitaler Pin für DAH

        self.dit = False;
        self.dah = False
        #self.ktimer = 0
        self.ktimer = time.ticks_add(time.ticks_ms(), 0)
        #self.ktimer_end = 0
        self.ktimer_end = time.ticks_add(time.ticks_ms(), 0)

        self.in_char = True
        self.in_word = True

        self.char = ""
        self.word = ""

        self.IDLE = 0; # value of state maschine 
        self.CHK_DIT = 1;
        self.CHK_DAH = 2;
        self.KEYED_PREP = 3;
        self.KEYED = 4;
        self.INTER_ELEMENT = 5
        self.keyerState = self.IDLE
        self.keyerControl = 0  # keyerControl = IAMBICB;      // Or 0 for IAMBICA

        #  keyerControl bit definitions
        self.DIT_L = 0x01  # Dit latch
        self.DAH_L = 0x02  # Dah latch
        self.DIT_PROC = 0x04  # Dit is being processed
        self.PDLSWAP = 0x08  # 0 for normal, 1 for swap
        # self.iambic_mode  = 0x10     # 0 for Iambic A, 1 for Iambic B
        self.LOW = 0
        self.HIGH = 1
        self.threshold_key = cfg["threshold_key"]
        self.iambic_mode = cfg["iambic_mode"]
        self.char = ""
    def state_key_dit(self):
        """Liest den Zustand von DIT, zuerst über Touch, dann über Digital-Pin."""
        try:
            self.touch_val = self.touchdit.read()  # Touch-Wert lesen
            if self.touch_val <= self.threshold_key:
                return self.LOW                    # Touch-Pin aktiv
        except ValueError:
            pass                                   # Fehler ignorieren und Digital-Pin prüfen

        # Fallback: Digital-Pin abfragen
        return self.pin_dit.value()                # Wert des digitalen Pins zurückgeben

    def state_key_dah(self):
        """Liest den Zustand von DAH, zuerst über Touch, dann über Digital-Pin."""
        try:
            self.touch_val = self.touchdah.read()  # Touch-Wert lesen
            if self.touch_val <= self.threshold_key:
                return self.LOW                    # Touch-Pin aktiv
        except ValueError:
            pass                                   # Fehler ignorieren und Digital-Pin prüfen

        # Fallback: Digital-Pin abfragen
        return self.pin_dah.value()                # Wert des digitalen Pins zurückgeben

    def update_PaddleLatch(self):

        if (self.state_key_dit() == self.LOW):
            self.keyerControl |= self.DIT_L
        if (self.state_key_dah() == self.LOW):
            self.keyerControl |= self.DAH_L

    def cycle(self):
        if self.keyerState == self.IDLE:
            self.char = ""
            self.update_PaddleLatch()
            if self.keyerControl & 3:
                self.keyerState = self.CHK_DIT
        elif self.keyerState == self.CHK_DIT:
            # See if the dit paddle was pressed

            if (self.keyerControl & self.DIT_L):
                self.keyerControl |= self.DIT_PROC
                # self.ktimer = cw_time.dit_time()
                
                self.ktimer   = time.ticks_add(time.ticks_ms(), int(cw_time.dit_time()))
                self.keyerState = self.KEYED_PREP
                self.in_char = True
                self.in_word = True
                self.symbol = "."
            else:
                self.keyerState = self.CHK_DAH;


        elif self.keyerState == self.CHK_DAH:
            # See if dah paddle was pressed

            if (self.keyerControl & self.DAH_L):
                # self.ktimer = cw_time.dit_time() * cw_time.get_ratio() #ration
                self.ktimer = time.ticks_add(time.ticks_ms(), int(cw_time.dit_time() * cw_time.get_ratio()))
                 
                self.keyerState = self.KEYED_PREP
                self.in_char = True
                self.in_word = True
                self.symbol = "-"
            else:
                self.keyerState = self.IDLE;

        elif self.keyerState == self.KEYED_PREP:

            self.Key_state = self.HIGH
            self.decoder.begin(time.ticks_ms(), self.symbol)
            cw(True)

            #self.ktimer += utime.ticks_ms()  # set ktimer to interval end time
            self.keyerControl &= ~(self.DIT_L + self.DAH_L)  # clear both paddle latch bits
            self.keyerState = self.KEYED  # next state

        elif self.keyerState == self.KEYED:
            # if (utime.ticks_ms() > self.ktimer):  # are we at end of key down?
            if time.ticks_diff(self.ktimer, time.ticks_ms()) < 0 :   
                self.Key_sate = 0
                cw(False)
                self.decoder.end(time.ticks_ms())
                 

                # self.ktimer = utime.ticks_ms() + cw_time.pdit_time()  # inter-elemet time
                
                self.ktimer = time.ticks_add(time.ticks_ms(), int(cw_time.pdit_time()))
                self.keyerState = self.INTER_ELEMENT  # next state
            else:
                if self.iambic_mode == 16:
                    self.update_PaddleLatch()  # early paddle latch in Iambic B mode



        elif self.keyerState == self.INTER_ELEMENT:
            self.update_PaddleLatch()  # latch paddle state
            #if (utime.ticks_ms() > self.ktimer):  # are we at end of inter-space ?
            if time.ticks_diff(self.ktimer, time.ticks_ms()) < 0 :    
                # self.ktimer_end = utime.ticks_ms()
                self.ktimer_end = time.ticks_add(time.ticks_ms(), 0)
                if (self.keyerControl & self.DIT_PROC):  # was it a dir or dah?
                    self.keyerControl &= ~(self.DIT_L + self.DIT_PROC)  # clear two bits
                    self.keyerState = self.CHK_DAH  # dit done, check for dah

                else:
                    self.keyerControl &= ~(self.DAH_L)  # clear dah latch
                    self.keyerState = self.IDLE  # go idle

def cw(on):
    if not on:
        tx.drive(False)
    cwt.tone(on)
    if on:
        tx.drive(not command.active and not command.feedback)

class Ticker:
    def __init__(self, oled, player):
        self.oled, self.player = oled, player
        self.line = ''
        self.dirty = False
        try:
            import writer, freesans20
            self.font = writer.Writer(oled, freesans20, False)
        except ImportError:
            self.font = None

    def emit(self, text):
        self.line = (self.line + text)[-16:]
        self.dirty = True
        sys.stdout.write(text)
    def draw(self):
        self.oled.fill(0)
        self.oled.text('%s  %2d WPM' % (tx.status(),cw_time.wpm_t),0,0)
        if self.font:
            while self.font.stringlen(self.line) > 126:
                self.line = self.line[1:]
            self.font.set_textpos(1,10)
            self.font.printstring(self.line)
        else:
            self.oled.text(self.line,0,16)
        self.oled.show()
        self.dirty = False

def run():
    oled = ssd1306.SSD1306_I2C(128,32,machine.I2C(1,scl=Pin(18),sda=Pin(19),freq=400000))
    oled.rotate(0)
    oled.fill(0)
    oled.text("DL2DBG 1.0",0,0)
    oled.text("TX OFF",0,16)
    oled.show()
    player = Player(cw, cfg["wpm"])
    ticker = Ticker(oled, player)
    menu = LocalSpeed(cfg.get("cq_txt_liste", []))
    button = TouchPad(Pin(14))
    command_pin = TouchPad(Pin(27))
    global command
    command = ModeCommand(pad,player,ticker,cwt,cw_time)
    command.settings = settings
    command.tx = tx
    command.audible = bool(cfg.get("sidetone_enable",True))
    pad.decoder = PaddleDecoder(pause_unit(cw_time), command.emit)
    pad.decoder.verbose = bool(cfg.get("decoder_enable",False))
    while True:
        now = time.ticks_ms()
        dit = not pad.state_key_dit()
        dah = not pad.state_key_dah()
        pressed = dit or dah
        try:
            touched = button.read() <= 201
        except ValueError:
            touched = menu.raw
        try:
            cmd_touch = command_pin.read() <= 201
        except ValueError:
            cmd_touch = None
        if cmd_touch is None:
            cmd_touch = command.raw
        if command.active and (pressed or pad.keyerState != pad.IDLE):
            command.last = now
        if not command.active and (pressed or touched):
            if command.label:
                command.label = ''
                ticker.dirty = True
        was_tuning = command.tune
        if was_tuning and cmd_touch:
            command.armed = False
        command.update(now,cmd_touch,not (was_tuning or pressed or touched or menu.edit or menu.cq
            or pad.decoder.pattern or pad.keyerState != pad.IDLE))
        old_edit = menu.edit
        old_cq = menu.cq
        old_index = menu.index
        captured = menu.update(now,touched,dit,dah,pad.keyerState == pad.IDLE and not command.active,player)
        if not (player.queue or player.busy):
            command.feedback = False
        cwt.onoff(command.active or command.feedback or command.audible)
        if was_tuning:
            command.tune_step(now,dit,dah,cmd_touch)
            tx.drive(command.carrier)
            captured = True
            if not command.tune:
                menu.block = pressed
        if command.frequency(now,dit,dah):
            captured = True
        if old_edit != menu.edit or old_cq != menu.cq or old_index != menu.index:
            ticker.dirty = True
        manual = pressed or pad.keyerState != pad.IDLE or (pad.keyerControl & 3)
        if pad.keyerState == pad.IDLE and sync_speed(player, cw_time, pad.decoder):
            ticker.dirty = True
        if pressed and (player.busy or player.queue):
            player.stop()
            menu.block = True
            captured = True
        if captured:
            manual = False
        elif manual:
            pad.cycle()
        else:
            player.cycle(now)
        pad.decoder.poll(time.ticks_ms())
        if ticker.dirty and not manual and not player.busy:
            if command.label == '/':
                oled.fill(0)
                for i,line in enumerate(command.overview()):
                    oled.text(line,0,i*11)
                oled.show()
                ticker.dirty = False
            elif command.label:
                oled.fill(0)
                oled.text(("CMD " if command.active else "MODE ") + tx.status(),0,0)
                oled.text(command.label,0,16)
                oled.show()
                ticker.dirty = False
            elif menu.cq:
                oled.fill(0)
                oled.text("CQ %d/%d %s" % (menu.index+1,len(menu.texts),tx.status()),0,0)
                preview = menu.preview()
                oled.text(preview[:16],0,11)
                oled.text(preview[16:32],0,22)
                oled.show()
                ticker.dirty = False
            elif menu.edit:
                oled.fill(0)
                oled.text("WPM %2d   %s" % (player.local,tx.status()),0,0)
                oled.text("DIT -    DAH +",0,12)
                oled.text("WPM: Ende",0,23)
                oled.show()
                ticker.dirty = False
            else:
                ticker.draw()
        time.sleep_ms(1)

tx = TxGate(lock)
cwt = cw_sound(12)
try:
    cwt.set_tonfreq(cfg["sidetone_freq"])
    cwt.volume(cfg["sidetone_volume"] * 200)
    cw_time = cw_timing(cfg["wpm"],cfg["weighting"],cfg["ratio"])
    pad = Iambic(32,33)
    run()
finally:
    lock.value(0)
    cwt.pwm_ton.deinit()

