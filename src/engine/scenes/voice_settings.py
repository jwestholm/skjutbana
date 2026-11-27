"""Voice settings and Jimmy's short rehearsal, inside the application's own projection area."""
import pygame
from src.engine.scene import Scene
from voice import settings

PRACTICE=[
 ('Väck rösten','Säg: Spelet. Vänta på att lyssningsläget visas.'),
 ('Se kommandona','Säg: kommandon. Läs listan för den här skärmen.'),
 ('Navigera','Stäng provet med Tillbaka. Säg Tillbaka igen för menyn. Prova Upp och Ner.'),
 ('Öppna dart','Öppna Dart via menyn. Säg Spelet, sedan nästa sida och regler. Spelnamn väntar på nya talprov.'),
 ('Spärrade poäng','Ångra, Miss och Rätta ska aldrig påverka pilar eller poäng.'),
 ('Skyddat avslut','Säg Avsluta. Svara Nej. Spelet ska fortsätta.'),
 ('Vila','Var tyst i 30 s. Upp ska sedan ignoreras tills du säger Spelet.'),
 ('Fällor','Säg: Vi kanske ska avsluta snart. Det ska inte bli ett kommando.'),
]
class VoiceSettingsScene(Scene):
    def __init__(self):self.row=0;self.practice=False;self.page=0
    def controller(self):return getattr(self,'voice_controller',None)
    def handle_event(self,event):
        if event.type!=pygame.KEYDOWN:return
        if self.practice:
            if event.key==pygame.K_ESCAPE:self.practice=False
            elif event.key==pygame.K_RIGHT:self.page=(self.page+1)%len(PRACTICE)
            elif event.key==pygame.K_LEFT:self.page=(self.page-1)%len(PRACTICE)
            return
        if event.key==pygame.K_UP:self.row=(self.row-1)%4
        elif event.key==pygame.K_DOWN:self.row=(self.row+1)%4
        elif event.key==pygame.K_RETURN:
            if self.row==3:self.practice=True;return
            c=self.controller()
            if c:
                name=('enabled','operator','fallback')[self.row]
                c.configure({name:not c.config[name]})
    def render(self,screen):
        screen.fill((16,24,30));f=pygame.font.Font(None,32);small=pygame.font.Font(None,25)
        screen.blit(pygame.font.Font(None,44).render('Röststyrning',True,(245,240,210)),(32,24))
        if self.practice:
            title,text=PRACTICE[self.page];lines=[f'Prov {self.page+1}/{len(PRACTICE)}: {title}',text,
                   'Vänster/höger: annat prov. Tillbaka: stäng provet.']
        else:
            c=self.controller();cfg=c.config if c else settings.load()
            lines=[f'{"> " if self.row==i else "  "}{label}: {"På" if cfg[key] else "Av"}'
                   for i,(label,key) in enumerate((('Röststyrning','enabled'),('Röst: operatörsläge','operator'),
                                                     ('Kameramikrofon som reserv','fallback')))]
            lines += [('> ' if self.row==3 else '  ')+'Visa röstprov',
                      'Upp/ner: välj. Enter: ändra. Esc: menyn.',
                      'Väckord: Spelet. Aktivt 30 s efter senaste godkända kommando.',
                      'Poäng och träffar rättas alltid med tangentbordet.']
            if c and c.error:lines.append(c.error)
        y=95
        for text in lines:
            line=''
            for word in text.split():
                if small.size((line+' '+word).strip())[0]>screen.get_width()-70:
                    screen.blit(small.render(line,True,(235,235,220)),(35,y));y+=32;line=word
                else:line=(line+' '+word).strip()
            screen.blit(small.render(line,True,(235,235,220)),(35,y));y+=40
