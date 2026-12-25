#!/usr/bin/env python3
"""Room screen for the Waveshare panel. Run this file: python3 ui.py"""

import base64
import colorsys
import json
import math
import os
import select
import signal
import struct
import subprocess
import threading
import time

import pygame

from screen import state
from screen.lights import (
    brightness_sender,
    draw_lamp,
    queue_brightness,
    queue_color,
    refresh_connection,
    send_state,
)
from screen.panel import (
    BAR,
    BG,
    FB_H,
    FB_W,
    FONT,
    HEIGHT,
    LINE,
    OFFLINE,
    ON_YELLOW,
    ROOM_BORDER,
    TEXT_GREEN,
    TEXT_GREY,
    TEXT_WHITE,
    WIDTH,
    fb,
    font_bri,
    font_room,
    font_status,
    present,
    screen,
)
from screen.plans import (
    BEDROOM_DOTS,
    LIVING_DOTS,
    MEROSS_RADIUS,
    OFFICE_DOTS,
    draw_bedroom,
    draw_living,
    draw_meross_plug,
    draw_office,
    living_outline_centers,
)
from screen.presets import (
    CLOSE as PRESET_CLOSE,
    PANEL as PRESET_PANEL,
    apply_preset,
    close_maker_panel,
    draw_active_preset,
    draw_maker,
    draw_maker_banner,
    draw_preset_menu,
    handle_maker_tap,
    open_presets,
    poll_spoken_name,
    preset_at,
    refresh_presets,
    toggle_maker,
)
from gpiozero import Button, RotaryEncoder
from screen.lights import note_hardware_slider, set_brightness_from_steps
from screen.fan import FAN_HOT_C, apply_fan, release_fan
# Four quick colors beside the dial. The dial itself sends any hue.
HUE_COLORS = (
    (0, (230, 40, 40)),
    (14000, (245, 210, 40)),
    (25600, (50, 200, 70)),
    (46920, (60, 90, 255)),
)
_WHEEL = {}
MENU = pygame.Rect(16, 78, 288, 360)
CLOSE = pygame.Rect(232, 86, 64, 28)
SLIDER = pygame.Rect(32, 196, 256, 28)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(BASE_DIR, "ui_settings.json")
LOGO_SVG_PATH = os.path.join(BASE_DIR, "Ferdi_logo.svg")
LOGO_PNG_PATH = os.path.join(BASE_DIR, "Ferdi_logo.png")

LOGO_SVG_TEXT = '''<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<!-- Created with Inkscape (http://www.inkscape.org/) -->

<svg
   width="210mm"
   height="297mm"
   viewBox="0 0 210 297"
   version="1.1"
   id="svg1"
   inkscape:version="1.4.4 (dcaf3e7, 2026-05-05)"
   sodipodi:docname="Ferdi_logo.svg"
   xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
   xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
   xmlns="http://www.w3.org/2000/svg"
   xmlns:svg="http://www.w3.org/2000/svg"
   xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
   xmlns:cc="http://creativecommons.org/ns#"
   xmlns:dc="http://purl.org/dc/elements/1.1/">
  <title
     id="title11">LOGO</title>
  <sodipodi:namedview
     id="namedview1"
     pagecolor="#ffffff"
     bordercolor="#000000"
     borderopacity="0.25"
     inkscape:showpageshadow="2"
     inkscape:pageopacity="0.0"
     inkscape:pagecheckerboard="0"
     inkscape:deskcolor="#d1d1d1"
     inkscape:document-units="mm"
     showguides="true"
     inkscape:zoom="1"
     inkscape:cx="397.5"
     inkscape:cy="350.5"
     inkscape:window-width="1920"
     inkscape:window-height="1057"
     inkscape:window-x="-8"
     inkscape:window-y="-8"
     inkscape:window-maximized="1"
     inkscape:current-layer="layer1">
    <sodipodi:guide
       position="-133.73684,166.38948"
       orientation="1,0"
       id="guide2"
       inkscape:locked="false" />
  </sodipodi:namedview>
  <defs
     id="defs1" />
  <g
     inkscape:label="Layer 1"
     inkscape:groupmode="layer"
     id="layer1">
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linejoin:bevel;stroke-dasharray:none;stroke-opacity:1;stroke-linecap:round"
       d="M 100,50 V 250"
       id="path2"
       sodipodi:nodetypes="cc" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linejoin:round;stroke-dasharray:none;stroke-opacity:1;stroke-linecap:round"
       d="M 50,200 100,150 50,100 90,59"
       id="path3"
       sodipodi:nodetypes="cccc" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linejoin:round;stroke-dasharray:none;stroke-opacity:1;stroke-linecap:round"
       d="M 150,200 100,150 150,100 110,59"
       id="path4"
       sodipodi:nodetypes="cccc" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linejoin:bevel;stroke-dasharray:none;stroke-opacity:1;paint-order:markers stroke fill;stroke-linecap:round"
       d="m 50,200 c 6.735488,0.0273 49.892806,48.11066 50,90 v -2.6625"
       id="path5"
       sodipodi:nodetypes="ccc"
       inkscape:transform-center-x="1.8047467"
       inkscape:transform-center-y="4.716825" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:none;stroke-opacity:1"
       d="m 150,200 c -6.73548,0.0273 -49.89281,48.11066 -50,90 L 99.91158,287.07292 100,250"
       id="path6"
       sodipodi:nodetypes="cccc"
       inkscape:transform-center-x="-1.8047448"
       inkscape:transform-center-y="4.716825" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:none;stroke-opacity:1;paint-order:markers stroke fill"
       d="M 67.5,65 100,33.5 132.5,63.499999"
       id="path7"
       sodipodi:nodetypes="ccc" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:none;stroke-opacity:1;paint-order:markers stroke fill"
       d="m 50.000002,100 c 6.17485,0.39887 14.68665,3.69838 22.93789,9.05677 13.99954,9.09135 27.249038,24.10949 27.062107,40.94323"
       id="path8"
       sodipodi:nodetypes="csc"
       inkscape:transform-center-x="24.870848"
       inkscape:transform-center-y="5.8208333" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:none;stroke-opacity:1;paint-order:markers stroke fill"
       d="m 150,100 c -6.17485,0.39887 -14.943,3.69838 -23.19424,9.05677 C 112.80622,118.14812 99.813069,133.16626 100,150"
       id="path9"
       sodipodi:nodetypes="csc"
       inkscape:transform-center-x="-24.870848"
       inkscape:transform-center-y="5.8208333" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:none;stroke-opacity:1;paint-order:markers stroke fill"
       d="m 50,200 c 20.142259,0.3313 50.06164,-1.1956 50,-50"
       id="path10"
       sodipodi:nodetypes="cc"
       inkscape:transform-center-x="25.135416"
       inkscape:transform-center-y="5.5554623" />
    <path
       style="fill:none;stroke:#000000;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:none;stroke-opacity:1;paint-order:markers stroke fill"
       d="m 150,200 c -20.14226,0.3313 -50.06164,-1.1956 -50,-50"
       id="path11"
       sodipodi:nodetypes="cc"
       inkscape:transform-center-x="-25.135419"
       inkscape:transform-center-y="5.5554623" />
  </g>
  <metadata
     id="metadata11">
    <rdf:RDF>
      <cc:Work
         rdf:about="">
        <dc:title>LOGO</dc:title>
      </cc:Work>
    </rdf:RDF>
  </metadata>
</svg>
'''
LOGO_PNG_B64 = 'iVBORw0KGgoAAAANSUhEUgAAAJYAAAFoCAYAAAC17gI/AAA0/ElEQVR4nO2dd9htRXX/176VepHem3SuBkUNCkFRFAWUaBSNUbHGGI0aNXZj+xmFmEBUIirGoDQRKRJFosYSBAUBDeXSVLiAdO6FK+W29/38/phZd9aed/Y5+9R3n3Pm+zznOe97ZvbU715rzZomkpGRkZGRkZHRHsBcYO5slyNjTAAUwBzz/xygmM0yjQLmtI8yufAEKoqimAb2B54ehWVkdAYrqYBPAFM4fBmY73/PL2ZGfUSk+hdPqClgrf/7PGADH57JldEeEam+4Im01nzW+N/+B9jMx8tGfUY1IlJ9xZBqCpg2kkvJdRmwo48/b3ZLn9FIeFIVftT3n5GkArgFuMb8ruRaAuzl08iSKyNAXQjAfOA0T5g1hlR3AU8CNgEuSZBuKfBkn1aWXBnB+AYWAt8ypFKJdDuwn4m/EfDdBPnuBZ7t42RyTTIMqTbAjfRisiwFnuDjzDXxFwCnJ+L/ETjKx5lH9nVNHiJSWQmkkurmlO1k1GYBnJhQi6uAV/m4mVyTBEOqjYEfJCTPEuDxPs4Mg5zy6PGfInJN40aOb9PnM7kmAEoUYDPgpwlJdTXBhVA5yvPk0rTe559VJ6p66T/qw/P84jjDEGEr4BcJUl0FbGfjtknPkuvNPp3pSDUe78PnkL304wdDgG2ByxPq7zJgaxu3ZroFfhQIvBx4NGF3fVVVYibXGMGQakcvlWJJ9XNgCxu3izyUXM8HHkyQ63xgQx8nk2vUYUi1M8Fzbkn1U8KcX08dbsh1IHBnIq88vzgOMKTaA7g+0dEXARv5OH2RIoZcTwR+l8jzcjqw4zIaBtPBiys6+AJgPR+nr6rJEHpX0vOL1xF8ZNlLPyowpPoT3JRM3LHfHhSpTBmUXFsDlxpiq811K/BUW96MBsOQ6snAHxKS6kzcvODAR2gEJ+oi4MIEwe8FnmXLndFAGClxAG5FQtyRp+JWMHRMKrr0Q1GeXzzTlEkl10PAkT5OngJqGoykOhi4L0GqkwnzfB2TKvV3J88rYYAvJci1CniN1iOTqyEwpHoOsCzRcSf68KLTTjOE2BI/muuyjKn5RZ0CmvafPL/YFBhSvQC3bCUmlZ1S6ZRUqlpf4VXrA6bzu5FcdeYXP6h5Z3LNEgypjgIeS5DqWB/eDalUUq0H/IaApcA2mm4XZbbk+hsjsWy5/8XEzV76YcKQ6qXeRolJ9Qkf3tWbb9TW1rj17ngCLAf2tHG6SNvOL74SWJko/9fw9lYm1xAQdcorKkj1YR/etToxxNoS+L2RWMuB3W2cHupi1bidX7T+trx/cRgwnfFqYLVRI2qjvNeH9zRdMgxiRfU5CLjb52H9bj8kzy8OFqYT3kjY62dJ9U4f3nMHDItYPh2t134mLyu5fgVs7+NkcvULlA3et/rGjkn1tz68Lw0/TGL5tJRcj8etYo0l1xKTbyZXr4hI9W7fyLH/500+vG/OxWETy6en9dyGsH/Rzi/egt+KRp4C6h4RqT4QkUr/PsaH99VjPRvEivLdBLesJybXPeT5xe4RkeqjCVKtAV7pwztq4DoE7BexuiG7yTveRGvnF1/k4+QpoLqISPUJ35jWnfAo8Bc+fH6H6c4xf1d2SK/Esum3y6sqf/N8an7xMeAvfXgmVztEpPrnRIOuAI7w4bUlVUSqBe06oh8Sy+e5nhKrS3JpOY6N2kIHL2/14XkKqApR538uQaqHgOf58E5IpasaFuDOvHoI+G/CrpwZHdItsYyU2RA4C3gYtx2/qyXQ0Yv2QV+GeH6xZ4fw2MJ0fgGclCDVcuA5Pm6nkkqPJzrVp7Xaf3/Wx0ntdu6WWEqCv4/y+n6P5FJ3xN9Q3r+o5DrOtmMn6Y8tTOcXuD14Sir14dwPHOzjdkwq//d/+LTWEKaBTvBhgyDWPxhiaT2+B6xf9WyNumjaryQ96f4lU9/JngIyHTiXcDaVbay7gWf4ON3aVNb41U7+HbCDLUNFubpVhYtwm2CVzHZ/4cKq52vUSyXXkTh7M67X2Ya8k+lINZ03j/TZVLcBT9I4HaRrSfX5BFl/D+xjy9CibB0b74Zc2wBXJup1Nj2sXKC8WvaeBLl+CGzaqoxjC9Nx6wPnVnT+Yh+n0y3vmvYJiUZfWifdXogVPb898OsEuU7vE7n2w+34idO/lLBubDJsLtPoGxN2r9hGuZEuzvWMSHVcgqx3EiRgy3R7JZbNA9gBuDZB8m/QpSsiSn833Fxi3I5XA9tq23Sa/kiBoCY2AX6UaIyWZ1O1Stc09CcTnXgP8DQf3lat9oNYUTq7AjclyH6yxuuRXNtTPuxEByhfrlvnkQVlH89PE6S6BtjZx+mWVDr9YzvvPuAgH16rgftFLFsX3Fb/m029tXwnaXo9kmszwkFySqxTO6n3SMI0wEd8pe1Q/Aq6XHNk0n1/glTLgD/rNN1+Eisq4z6U11xpOb+gafZIrg2AU4BHcGv19+20rCMHgsGp9o86D38BbOXDuiXVe3xadqJ6BcGp2mm6fV/dYMq6GDfijcn1r5pul+Ra58PCqd5FnaYxkjAV3wHn41mDcxp2dYyQ6ah3JEj1MHCYD+9YDQyCWLYsuCMAdLe2VYuf0bp1SS47vzh5GzFwboZdDTk6USvWpnpLglSPAIf78NqrH6I8BrYey5DrAMp+KC3/J314T5tBun12ZGEr3c1bZUj1Rt8R06ZTVgIv9uFdG6yDJJYtG/B03OEgMbk+pnWdOIL0gm7FtOmQYyhvqNDvo31443fpUPagLzfk0onl9/ejLhltYDriryjP8E/Tw4rSiryGvf3r2YQjAtYYcr3Lh2dyDQKmA46ukFSvsfH6kN9sbP86jPLEspLr7TZeRp9gGv7FlHc+6x2Cb7Lx+pTnbG3/egFu8BGTS7e35WXI/QDlZSKpBn+LD++rqhg2sXx6WtcXJV6gaeCNNl5Gl6jxFg9MRcwGsXyaVuWvMXVWlX+MjZfRIUwDH4pzdsakepeNN4D8Z4VYPl17Ek08SJnC3C42iPzHFlQPw9XHs24YzoDsjdkklk9b2+A1RhXaPZUvs/Ey2sA06EG4te4xqT7iwwfqOJxtYvn0Y0ewnV1YBfy5D8/kagXTkE+nfEDtjMPUhlCWWSeWz0NftNTU1aPAC228jAiGVE8iPX/2KY03SEllytMIYvl8lFx/V0Gu5/vw7ES1MA23L+mbJHT/39AmVptELJ+XvnjvSpDrj3Sx53KsQXmN0q0JSfVvPnyos/VNI5bPr9WCxuXAM334ZJPLNNRehANk7dokPZ996EtAGkosu1zowwly3U+HS7DHDqaBdiOsA7eN9BUf3tUOlj6Ur3HE8nna7fYfryDXn/rwybK5DKl2xl2xppJKbapTVErNRuf5sjWSWD7f1C0XVtLfTc1tbmMDQ6odSZ+1+Q3C/cmzNtnaZGL5vC25Ppsg123AE334eKtFQ6rtSO8O/paJM6sz+E0nls+/ate3ksvu+h5PcpkG2IL0YRnn0sNhGf3GKBDLl8GS698T5Po94SaN8VKLpuKbU75tVCXVf9GwGxhGhVgi60bNWt4vJ9r3BrrYXd5omApvBvwsUenvN41UIqNFLJHgksHZp19LtPN1dLHLvJEwnbMx8D8JMf2jJpJKZPSIJVIi1xzgjAS5rgF29HFHk1ymY9bHnfcZk+piGnyG0ygSSyQMenBXFJ+VaPdfE06gaVz5W8J0ygY4+yl+cy4FtvBxGvnmjCqxREplX4g7QTBu/8ua3v4zYCq1HvCdRKV+CWzu4zS2UqNMLJEZGuOCRD/83PRDY+shImH6hZlHP6oYvopwylxjSSUy+sQSmfGSpw64uxh4nI/TzP4wpLKGo9Xt1xAOk21mJQzGgVgipXpsRPUAamMbtzGgPBo5JSGprmXEhrrjQiyRUl02IX3gXfNcPkZSFZT9J0qqG4BdfNyRIJXIeBFLpDSdtjnlK+ua56SmPJ2Qukjod6YTRoZUIuNHLJEZMyB2Wk3JdT6wno07G4Vsd+/NrYSz1EeKVCLjSSyRkuTahrAQwPbbt5it1SWkZ9Wt+lsKPMFWZNQwrsQSKZFrR+D/EpLrjKGTKyJV6tq3OwnXy44kqUTGm1giJXLtRFhsaTewfJ0wKBs8uQjLYv9fojD3Ak+x8UYV404skRK5dsENsmIh8VUfPjhyUV7I/5FEIe6ji8uUmopJIJZIiVx7mHr27Qz6dpmnLmO0pHqAcJb6yJNKZHKIJVIi1z6E3VJ9O4O+KlNLqtRZ6g8Bh9gCjgMmiVgiJXLtS/kMejVz9G7H/pCLYFO9M0GqRwjbu8dCUikmjVgiJXI9CTcIU3Lp0VHHaryeyGVI9dYEqR6mi0u/RwWTSCyRUp8/hXBMuLW59AyN7o6sNOz9a5+gHvoF7iCKsT5CZ1KJJVIi1zMIp/5Mmf7Xo6Q6I5dp1NdRPklOJdWLfPiCrpnbcEwqsQjLnhb4/59KUItWY31Y49dNWBv0HYRjr/Ub3C6QzYANE8/OHZfGniRi4Qzy1IXrGwCPI+y2jk8W/Cd9vm0G/ntv4EHDUkzCa3G3dl2LW83wWmCnKB3dLTKyDT/uxFIyxRIHN81zDHAybrpnFWU1qDxQYZO8si+2jzSTRSKyvoiQCJ/rP4v95/Ui8ghwpYh8R0S+WxTFTcB0URT4DCmKYrr35sjoFUqAoiimgML30d4icqSIHCUi+4vIRm2SKURkShx/NjG/tcxY39Qvenbqqb0xpoDHCH4OjbMCuMhLsi1tujGrm4xxklgEu8lejrUN8CbcClK9akX7cI3vWyulLLTPz+6oEOZvO8lsyfUY4dx1xWqc2Jw2cW8HjscvnzGVbDzBxoVYGHXn/94fOAl3Io1i2vfdasp4jHAUukLtq2/gr+yjAwPeets/bRK0I8NjgQ/hToxZQ8CUKaQSbCVuEdnzUnk0EaNMLIKNq4SaB7wM+KEhxjRBGFjJtAa3P+FjwHsJ7ga9CAvgP00+nXkEInLpqMCS6w7CrfB/gptDvMQUHF9wSzBwC/pfaNJed+5AkzCqxIoItQB3CcFVhhwp6TSFW1H6QcLRRzt7gmn4OlIpoTomlSlkO3KtAJ7tw+fg3oyn4dSf7Yy1zHwzLvYE0w5s1Chy1IhlX1DcLujXGWIoOeI+WIq7n3t/T0IlZNV84Sn0a40W5YV9qhato+xB4FAfPs889zjgDcDlJm5cuWngB4SjDUsifDYxKsTCDIp82x3p21zbV19q1Rqrgf/FuRQ2N+mot73qkOFTtG/6Vu8KctlMlwHP8uELmWkwHobbYmQJttr8vwYnYveIG2u20HRixS8hzkN+kSmn+hstoc7B3fhRRGmol30x6WUzpygH+l5nqg16FZPLCGpxXlxx//szcdvu15rnrQRbgdPzWtFZk15NJhZlKbUVcKLpByWUtulK4DSCPawEUeljJZWqPzvprKQa2irSlOR6iMRB9gmCHYwboWDSsP6yK006syK9mkisqP0LnDr7gy9XrAXWAmfij4qMn/f/t1N/w1v3Tj2bSyXX3OjZuebZOcBLCQfc6nDWDodPxjtZY3IOGk0jFmXjfLF5MbXdrMvnR8CB0bMz+sJ/70tZ/dnNFP21qWpU0pLrMwmmLyOsKp2xrMYXWCu2AHg75eUZVpTfAhwZ5zuEOjaGWJRdM39P+d5o21ZLgJcQJFHSJopI9XuTVv9Hf11Utp1abEeu0kQ1bhvS6aYD7Vs4jfMWb+LjTsTtX1Eb70GQUupXsit5Pwls5OOue3ETaabUX8mmMnnPzui8BrmsWkwuCIQZo5vDCP4XfYs0vSXAAT7eWN9XSHle71W4DSu2TVRK/YhwWUByxYJJsx2phruXsBVorxbbksuHWRtiY5zjbqWpvEqvR4F3m0YfSOfOJrEIL+v6OEkNM23Q5cBb7TOtyEB7m6oRFzeUEJHr2AS5WqrFKC2rHg8FborS0zf12wzw0LDZIpYhwGLgiujF0rr/gODzaztjQZBU+1C2qaykGq6hXhe0l1wPEJyo7chl/SubAF/xacQjoOsI2/n7ukR62MSibFa8mHBtsa3vauB9Jl5bcyAi6i0mTUuqwTg/+4WocVLkWk4NtWjSs9LrNYSLx21jPwgcbeL3hVzDJBbll/K9BMlk63kzcLCPU2telXo21WCdn/0CfbK5ovSsfWDVg64TmwY+5OP0ZUPlsIhl8lmPcBpirPa/iTnluE79oja7NUoXmmhTtQNpm8s6UZdT0+YyaWpDbQh8NUpT0/0ibma/Z1thGMQyeWxGcCXETuIP+ji116+ZtoptqpSh3kz1V4UKcsU2V0dXzVIeOb7bNJRN93xgkcbvofwDJZbp/J0I66UsqR4EXuLjzKubF7R1fjbHpdAtKKuxnkaLUZpqOxzJTP8OuAWHW/s4XY0YB0ksU/4nUDao7aVKenBd7UGJSdeqv9G0qdqBejbXIT68G3I9CXfWadw5VwLb+TgdE2BQxDLl3h+3Cjcu96Wm3LVfiohUlqyja1O1A+3V4nKCK6KbxtwF+FWiMa/G73nslASDIBZBeh8A3GXaQUn1Hcy0TBfpWpvKkvVUwlKm8SCVIiLXcQly2cWC3TTqJrjpjZhcS4Bdu0i3r8SKSHVPglT/YV6UTtJt5/wcXUO9Lqhn0NdyokbpaqdtAHwv8cZeC2xv49ZIs2/EMp2/H2X1t240q+nRgUSB5DRNrP7Gw6ZqB9o7UTs26H1cJcL6wHkmXSXX5cBmNm7N9Hoilqnr7hWd39WBZrQ31L/BqI/+OgX1bK5DfHg35FpoyGUb+3+oeW9MP4hlSLUt4WRiW57jNZ0OSVXlp9J0T2XcDPW6oL3N1a1a1DQ3INx4ZSXX2RqvVaP3SixNG+fQ/YkhlZZDTyTullR7EUbDsU2lhvp42lTtUJNcOj/WDbk2ItxDbdM9zodX2lt9IJY+/3VDKs2/q9sfKNtUllTWo77uwqy66Y4lqHaiamP1Krm2Iu3Z/ttWafZCLFOfjybq8wPCLqRubKp9qLapJsNQr4uIXCnJ9WCX5LJq4w6TLrhFhIfZeNGzXRHLEOAvfXw7R/obwoxAty6FWxLtM7k2VTuQVou2U5YR5ha78XM9C7f61JJrKRUXb3dDLPPMnoT1VJrXfcC+PZR/b9Lq7zQm3aZqh4hcqXt6urW59I1/rSGsdswF+rZHz3RELMrGutp1mscqwk6jbj3qVTZVllR1QHu12PGqCBsX+Gyigz7pw+xmzk6JpfE/b0ilZX5fF+Wtmqax6i/bVJ2A9qPF5XRoc5lOmEP5bmRdKFjaZNsJscwzR/o49iypczRuXQKQtqliUmVJ1Q1qkKtjm8uktxvutEHtMHCXQurVtTbvlsQiqMBNgeujNG8kTCV1up5qb9LrqaxNlUnVDaIOtiqsa5vLSIO/SEiXz/owu9a+HbGUCCdGpJrCn2DYAfHbOT/tKoVsqPcC2hv093dBLu1AXeKsB5KsIVqP34ZYegbn4YZMSqx/s3l1UCZrqMfqLzs/+wnKBn3VaLG2QW+IugXwW5+GHp14MWYpcBtizcGdPXFZlMYSwp7HOhsfqvxUVv1lUg0CtJdcyzsklxL1JUbaaFpvMfEqieXD3+5/t8cwHW7zqFmO2E+lZTmdbFMNFjXIZW2uOp2qaZ0dSZzbCcuDt0oQa08ftiPhnhl99jSbdpv8q2wqlVSWVFlSDRK0N+jvp+ZtryadxYSjgWJDfpsEsfbyYf8SPfOgCau7pGZvgjqO1d94r/xsGmhvc9U26E06enm6PfpyO9whvbcaYj2EO6p6K8o7swE+ZtOskad1KVhD3dpUWf0NE/TJ5iL4obYgnMGpau1TuEWD+ju460G2JKxc0LhL8acQtyIDwVC3NlVMquz8nE3QXi3WcqIaCfKBiCx34m4avcEQ6x7chPYtUdz3d5DPXgT1Zxf/ZZuqKYjIpTZPlc1VdcqdSq2tKJ9zAG7b/q8NsZbijg63cZYSlsNUHXpmSXVzopx5lULTQNnmqjLoW9pc5vn3G0mipLHG+92U70qGcNtoFXFTLoVY/a2byxxEG2V0Ceo5USvJRZB6OxriTEdp2DTVZ7UM2MWmEaWrNtVepDeTnk4e/TUbtLe52pFLiXmyebYK65YE22cr0qvyU51Bdn6OBmhvcz1AhZ/LPHegIVDqElD7+6H2WZOWkmpPyn4qLccZ9OnIpYwhoQa57gMO8uH2Bg17/4/d3RNDD0S7Elhon9Xn/XeV8zOrv1EF1WpROzdp0BNsove0IJam8dHE81b9VdlUeUJ5lFFDci0jUosm/l6E64mtOrS3aT01eqbdeqpsU40LapCr0s8F/NLHsZdH6t/XWYlD2qaykirbVOOGiFz/ajrdkmudzWVI8jETl+hve5hHlfMzNfrLpBonUPZzVRn0KrnW899H+DDdcIGJ/3IfR413q/6qbKqs/sYRdOCK8HG2J5y8N2XI9RB+86mPF5Mq21STBtJqsRW59H7lKYJ9dSPh/IXYT6WS6kyCTZVJNQmoQa77CK6IryfCL/Rhe5OeUM6G+qSipuR6IvDXibCP49Rkyk91Btn5OdmgvUH/e8LRStMEVfgZwlKaePSXSZXRUnKpsW533ygeMURTEmabKqOMiFzHJ8gVQ0mVMtSzpMoIqJBcKWmlxLKkys7PjGpQtrmONySKobbW6SZ+Vn8Z1Ygk13EJcunfX6OLs0QzJhiUbyZdYQhlp3X0fK75s1vajJEA6VUKdnWDkute4On2mYyMJCJS3ZwgVYpcB/pnah8DmTFBMOovXk+VIpb1X5WW3MxuLTIaBSOp9gBuMnaUtasyuTLqw5Bq9wSpwN1q8VhEqv+lfB81uInrZ/i0MrkmGZGkutGoPyXNycBB/u9pQ6KDcRPRSiz9/d5MrglHRKrUGnW9JewZRvVpmJ5T+jlDLg27j2zQTyYiUqXWU32TsDz5WQny/LlJ6/jE8/dnck0YSNtUVlKdhTuwVkeJzzNxlDjH+DA9NfmEBLms5Mp+rnEGaZvKSqJvElYpKGleliDN232YPV1ZyWUJmJ2o4w7Szk8rqb6JWaRn4r8pQax/1DQpT1ynJFd2oo4rjFqzfiorWb5pJFS8q/nDCbKcGMWxE9eWXHY7fybXOIH2NtW3SKxSMM+dlCDW+T6sdK1cBbmyzTVuiEh1Q6KzzzKkqrrU8oLEc5dXPGPJ9W+J57Kfa9RBepqm0qZKPK8E+ZUhiM4b3kRQnfEFmu0k1z0Egz6Ta5RA2k8VuxRKp8tEz+s5WQsMKe2G1bsIN1fMWORXg1zZoB81UFZ/NyY6NWlTRWkoKXbF2UZQnpB+DHiKjZtIox25skE/KjCkejxpP1WlTVWRzjMNmfRbpdZLfJyWlxPQ3ubKfq4mg7L6s4a6JVWtLVoENflX/tnUMUbvsnFbpNWOXPcAB9RJK2PIoKz+2tlUde4P1PT+MUEsJcQXfZw6t3xVOVE13XvIo8VmwRAm9lNZm6rk/KyRphrvp0VkgqAKf9JhOdtJrvszuRoCIwV2I6i/0tIXathUFWkXuOMgLZkg2Fp3Axtq3A7SVHLZJTcpP1e2uWYDFaSy6sWO/mqTykirnSlv/YqJtRr4027Sb0Mua3Nlcg0TpF0KsU3V1akvJu0XJ8ikUAn2Zh+3I9VVk1zZiTpMUG/uryObKkpfbbaU4U702+dtmTrMJ0//NAW0V3/Wpup42zvmCCLgXJN+DJVYl9LBaLMiv3Y2V5ZcgwRl52eVTaUnGHd16osh1WY4dQTVp80ArKLFzV9182xDLqsWs83VT5BepTBD/dGFTRXlox18aAtSxeR6jS1jl/m2I9fdZCdqf0FZ/VXZVH05n4qg1o41nVsFzf8/7LM95F1lc1knalaL/QDVNpV2eE82VZSXXeRnb/5KjQjtEpprgY37VQZaS677Mrl6hCHVrsD1iTf4bHq0qaL8tEOfEEmqB3GXOSmWAcsNyaDGheYdlMOS6/MJcmU/V7egLKmqSNWVR71GnvGd0Nd4qaRYCvwmivM5m0YfypIil52mupvgnM3kqgPaOz/PZgBnfhJGhJdEpPm0IRLA7cBHDNnBTf2sZ9PpR3kS5MoGfTegeu4vZVP1k1Sa79NwUzWKR3Brsq4zv90DHALcFpHrBTatPpWryuay2/mzzdUKlP1Uqv6spPo2iWty+5R3fHHTKv99Ic6ndYsh1gpgW+CUKO4ZNq0+lq2d5LqXbHOlUUGqePTXN0M9yltV4OOAOyIp9DrcuneVTkqsbYDn+v/VgF8O7DaoMhpyfSHRPtnmikHaUJ9hU/k4fT9H3aT9epM3uA0Ti4BNKUusB4HH+2eu8b+p+vyQTbPP5ezEoJ9stRiRKmWof5sB2FQmf5VW84DLfJ6q2nSktw3hMiZwkmlvH/ahiFi/Azaxafe7vAly5WXOFrRXf+cwIJsqUYa/9HmqWlsJPM2HbZ0g1p4+bFeCj2vGgSEDKnMnNtdkkYv2zk9rqA/kGhGCtJoP/DySPGeYeFsmiLW7CT8hevY6YJHNYxBlp7XNdQ+TZnNR0/lJn/1ULcpxTCRxVuOH8D68HbH2IXjitQ7vsXkMqPwpcsU2l0rd8ZZc1LOpul6k10E5VFptSpjYVomjR0SqUV9JLFPWf4+IdRew0zDqQVotajnG34lK9XqqlE010Fu0TFk+ERHC7nCuQyyNszNh/ZamVTrqaIB1mVybi7JNtcR0gHbCbJBqP5xn3ZLhBI1jOqsVsewBbe8znarfz7F5DrBOk+fnoiyplphKD81Qj8pT+M+PI1LdBmxr4tQllqrVDYCrozSvATbVNIdQLy3ziaYcSq67CDbXaJOL9s7PbzNA52eL8uhGCbuu6o1RnFrEip45ysexF2UORSVqeWgtue5i1J2opG0q+wadwwCdn4nyKIGPMJ2u3+f6MLvYrzaxovhfMmkraV/nwwZ+BR3VatGuRB1NchlS7UJa/Z3LgJ2fFeXZHbjTlAec/bGrD08RpS6xVCVuEb1I4OYXh2bjtCDX6Pq5IlJdZyplDXVduzQMSaUNvCnwC1MePe/qaFvuxHO1iBXV/ZnAoxG5bmYILghTlpTNFavF0bC5SBvq8ehv4M5PUx5t2A2A/06U5xM+fIZK6IZYNi3grYnOvALY2ocPW3JVkeupttyNA9U2VYlUPs4wSbUQOC/RqOcQRoip4x67JZbtTGtvaTv8DNjMhzeFXM20uUj7qWzhrU01zNHfxrjFeloe7dxLaLMKoVti2TRx/jDdUW0HLr8gnGE68M6sQa7mGfSkbSr7hp7LcG0qVUU7ABcnyvNrgr+q1XGRXRPLhym5FgE/SZTjamAfLXMVwfuFiFw6BRU7UZthc1GWVFWG+rA86taHc5Ahg+3Ma6lpQPdKrCiNzXGXZ2p57HTLC+PyDwoV5IqdqGpzzQ65KNtUKefnOQxpQtm+8cDbKE/VaHkuJ0iqto3WD2JF6WwEfC/RmWtwc5baVnMZoPSis9HicNUiZUllSTU0m8o30FzKqvi/fP66W1nLcyGwuS17jfT7QqworfWA000ZbZv9L7BY4w+SYC3IZZ2owyUXaeenlQznMWCbivIk8frA3+PUim0g3Rr/hW5I3k9iaVz/KQgXP2nbKbkewl0JvIl5ZiAqiSbZXFQb6lZSDYRUmJOHzf9H4XxDEObnbCe9QctNh29/v4llyqyDixf7ztMOXU2YAroBdxT4QvPc3E7zq1kerecXE+QavM1Fe+fnufTZpiKoBLuKYB5wJGF1ghLKdoxVK12plEEQyz9jj+bekXAJ1LSvg5W2VwKvUILFbdJp3lX1ZKbksi/onQzKiUraTxWTqmfnp75BlG0nJdTWwFtw7gLFlO8MbYRlwHtNWXo5s2ogxDLpryM88GbCHKbWyZ7UfD3wbmCHqE3mEr14XZalnVrsv0FPWv1ZQ+88ulB/BK+3EsmO7Owm0sOArxJsKHBv9CrT+KuBMwj7/Xoeug+aWHE5cbur/x23Q0gJZusI7sU5F3gJfjASpTfPEq0TstUgV//W0BtS7UQ4caUjQz1Bnnkt4s7HEfjlwDeiDtW8VxFUxVrgu8CBlN/inkdTwyCWT6OgLL2ejDv1eaXJczXlMyXALUz8JvBq3KqNBS3S13ZvSTrKRK+yuXTpdnfagGBk7mpIZRfGnY+bh5ujZKkqcEX6c3G+nScCb8ANey8GHvbpW/KspPzmPorbzfOsKL1+HhQyFGLZ/CKC/SnwdcJZ8/g2WMnMk5wfBX6Jm5v8Gxw5N6amZGGm9tCjzHWuU9034FT2/v65yvQr58mKopjGrVO6UET2FpG1IjLXP3OqiLy2KAqAoigKKtJZICKbichW/rO9iOwkIjuLyB4+3S2jcuDzQkTmiMg8/3chIr8XkXNE5GtFUdxgSDynKIqp1s3XGUwbbCkil4nIrj7oQRF5WlEUv9U4/c5X//Ttu6uIvE5EjhaRfUzUKf8pxLVR3JcPiMiNInKTiCwVkdtE5A8icq//PFAUxcoa5TlORN4nrg+mfF53ichRRVFcAcxNtX1SHPoGPUBEThOR3X2Cc3z8B0XkK+I6fyNxZJvvP5v4z+P894YiskBENhCR9VL5eaz1nzk+vsVtIvJzETlLRH5UFMWjWk4RKfpNKMVsEcvkP1ccuab9/+uJyDNF5BUicoiIPD56ZI2EjlcBMCNZEVklIo/678fE1ech81np01nj/14tIm8QJxSQ8MIvE5HXFEVxYaodZlw769+SrUTkcnGSZcoXtFdMiyOPvmXzK9JdISK/FZFLReS7InJFURQPmDKWGnxQmG1i2XJI9ALhHKhPEZHDReRgEdlTRDZNPK4EQVxbzxNHil6hnFghIs8oimJJ3BaxjpwrrvMPEkeqx8QRQFWRTViZayVGkfgoUtLoMRFZLk5kXyYiV4nItSJyU9SQSsDpQUmopsJIrHVtWhTFQyLyYxH5sf99NxF5oog8WUQOEJF9xZkgG0hroUDio7/Pjf4uzP8iTuot8nkuEde/lcTSTvuxiFwvTqdPmzDNbK75rWqDgNpKq0TkPhG5W5xuXioit4vIrSJys4j8tiiKx0oPlr3sTBqZUvB2LCJBivkgiqL4rTgpf54PXyCObHuKExA7isguIrKdiGztP+uJ68cqCZbSVGoSzRFH2rtF5BIfVpLcJWIZY/wh4CgReYc43fp8cfaSJiy+YreJyEki8rA4afSAOPFodfYKcbp6VVEUa1M18G+dNta0f0snnkxViNWvJ9occcSbLopitTjBcH0Ub66ILBRHqo0l2MT62VwcQeaIyJtFZLEECTUtjmhrROT74gYCXy2K4tbaJoEZflrfik6h2NvcwTkvax3sSvDZlHwqbQs0C2DI7oZ+InIdzKcD355/9p9Nfa2r4QrCBemVy7rrZDCf4CSdB3yAsmdYCXYl4U6ZBYSZ/Dm2AE0lUQqjTKwqRH1h+0jneDcFLvL1nPb9q9/HY6bKPDd6qz/lubtnE87qtF74m4F9fZxmrJvuAeNIrBRMv26PWwwZ9+ty4KU+Tv+X8VBe8rEL8CufsZ03vA14so8z0uSaBGIZUtnZFUuqm4D9fJzBrss3hVmEm6fTwozVySbjTizTj3t6bRMLiUsJqymG04+U7a5vmEJZcs3uovweMc7EqkGq7xGOuxxu/1FefFe1zGJkD/waV2IZUu1uSGU1zrcJo/xZ26ljl1mckGD+3QQdPVKSaxyJZUi1E+mjOk9nAPcUdVvYdpdm3wrs4cNHhlzjRixTn62BqxJC4IzGkEoRkSt1mtwSYGcf3oxCt8E4EcvUZTPKt5s1l1SKiFwnJ96IKwiHYTSr8AmMC7Eon2f//QSpzieoyGbWh+DRLfxboORSyXURQzwcpBeMA7Eoe9pPTZDqB8BGPm6j62LfkIWEncm2Ml9nBKZ4xoRYKomOT/TDxYSDdxtdj3UwnbKIcBiGlVzH+vDGuiFGnViEWZJ3+3LbyeTrgW18eGPrkITpmG0pX22iE9dv8+GNHCmOMrGMpHqZL/O0IdUfCHO6jWz7tjAV3JfyJZNa0SN8eOMk16gSy7T5gbi7FbXNwR07cLAPb1ybdwQjkg/BXSliK3ovYdK6UW/PKBLLlHlnU2arJfQg39EmlcKQ69UJ0byEcMRQYzpq1IhF+YaMn/qy2rPm3+3Dx4NUCkOuj5hK6wjlO4TFZo0YKY4gsVQFfi3Rvp+zccYKlB2o/2nEtEqu431YIyo/SsQypHq/aVe7UqFRL23fYcT1eoRbTa24fq0Pn3VxPSrEMqQ63JfP3uNzHW6PaCPKOlCYDtuVsoEJbtTydB8+q5JrFIhlyrgHcHvUlg8QzlhohBYYOMxb9izCKSrWeTfrc4pNJ5aR/usTJpbVlQMVV7mMPQy53mEaxd4LvW7ecZbK13RiafvZU/i0/T7lw2bdpJgVmM77SqJxPuDDZuWNazKxDKle78tkp2vO0xdytl7KWQdlY/6Xhly6l+3ZPnzo5GoqsQypnsRMz/oNuENMxncEWBemAxdTPlIb3PajtteTDLhcjSGWeRE3orwHENzhazpdM1l2VRXMW/gK30h2yHyeiTe0t7ChxNJ2OsmQSl0177BxMjxIrx1SyfUeHzY0Y7RpxGLmtJjebAFwug/LpIpBefj8s0jMP8yQN8E2iVimLLsB90Vtcx0NnGttFEwD7gPcHzXgVbS5Y3BAZWkCsfTk44uiNnkMf8BvllZtYET+63zjWf/WST5s4B3aFGIRTISPm/ZQE+G9Pmwy/VWdgqAWTzGNqUbqi33YQBuzCcQypDqYMEOhL9lFPmxy/VWdwhBrc8qnoAD8juCCGOS9frNKLMo251VRG9yBO6Y721Wdwryth5gG1e/TfNggO3a2iZUaJavUfqWNk9EhCPbWZxKN+3ofNqj7/GaNWIZURxBO1dOX6qs2TkYXoLzcNvY0380At+3PFrFMnTejfHstvhw6ZZNVYC8wb+8BlO96BjjTh40TsbS+XzB11aUwR9k4GT3CNLZeeWtHiX9l4/Qxz6ETy9TzuSY/fYlOtHEy+gCjHuYSdlZrg98KbG/j9SnPoRLL1HFj4P+iOl5P8K5n10I/QVklrooa/hQf1s+OHjaxdKDyaVM3VYG6sTdLq0HAkOtTpvFVJfbV/hgmsUxezyCco68vzZd8WCbVoEB5lKi316tH+lr6OJc4LGKZOs0nTL5rnW4Ftu5XXhktYKTW87yqsD6e42ycHvMZFrG0Pu/06du5wFfZOBkDhukMvbdYibWScAx4T50+DGKZPHbHbdeyddGbvLKxPiwY9bG16XTtkAttnB7yGCaxTovqsAzYux95ZHQI0isq1ZB/tY3TZfoDJZaRunYHs6rAf7BxMoYMI7nskZTgNmFsauN0kfbAiGXKvZAwVaUG+y/xt2xlzBLMW78/bpeKJdenbZwu0h4ksbTc7/Jp2h3Mz+2l3Bl9gumkz0bEehh4gg/rmACDIpZJdyfgrqjMp3SbbkafYTpqK0MAVStn2zhdpttvYumLYC9aALdJ4vHdppsxAJjOekNCtTzfxukgzb4Ty6T5NMKxmUqs9/uwvH69KSAYw/OY6b2+uCkSy5Tz/KiM1xAO8s9+qybBSK3DDAl0+P4GG6dmen0llinfi3w6ej4F5KXGzYaRCGdFEuGmTiVCP4lFeT7w0qhsP+qmrhlDhCHDfsAffcfFxyLVsmH6TKz42CGVpFPAITZORkNhOvFfI8lwOx2cXNMvYhlptQhnS9kynVo3nVHD2FVIRPDfXxCRe0RkvoisFZEdRORtPmyYBrK28etF5Am+LPNF5FER+ewQy5HRK4zU+nikDu8DdvNhLV+qfkgsI622xK2tstLqi7asGSOANh16gg9r2aF9Ila8CcSuXpj1c0wzugAzr1XTTn2IcEd1Zaf2SizKxwToUdlK7r4tSMwYMkzHbgTcHHVs21sw+kAsJfb7orzvYwC7ijKGCNO574yk1oPALj4s2bmGWFt0SixD6k2YqYo/48OytBpVUB7qxxPU/+zDkh1siLUNcJsh1sPAPjZO4lkl9HsiQi8jHAuQpdUog2BAvzehknbwYTMIYoi1F7DCP6NTMJXHVlI+eyFWwS3JnDFCoDxCXBp19Cd8WIogSqwdCeumwG3YqFznZYj81kha3U8eCY4XTGd/MCKWPb2liJ6pMt6XUeELo7zk+DdRXuN7Z2ACk/LmqDf+VBG5S5zne42I7CoiL/dhVW1RRGGFVHvuNd4LRWQ/EZmS4GX/clSWscZEEKsoimlgXlEUd4jImVHwW4AFRVFMxVJLH4/+R6rJMe2//85/T/nv84uiWALMLYpiOvFcxqgiMsZ144WuMni5D5ubiL81wWVQqQqNurVHEOkq1oPi+OOOiamol1pziqK4UUTO9j+rRHmTjzOVfLiMKomlkui1/nu1OGl3YVEUl5hnM8YNRgodZKSVjtyeHsWxEmupifsA0aYH870bzs8FwTXxEh82EUa7YmIkloiTWv77EhH5mf95tYjME5FjNFr8WPRbSmJpO75aRDYUNzCYIyLXiMh3fZ51pOHYYKKIJVKSHF/z39oGRwPbtjDiq9IriqJYCywSkVdGwV8vimLNpEkrkQkklgRb6L9E5BZx0mqtiGwhgRit2qVKWh0hIntJcDHcJ8GWm7iR4MQRqygK/LB/hYic5n/Wjj/ah01JUH8pvxWJv1WVWhfDbT69bLRPAoyxvThhbP+ZD9OJ5G0J66nAzTHuEsXZl3DEY+ximDg1KDKBEkuk5Hq4TkR+4n9e679frdGib4WVPhr2MhFZKMHF8EvjYpg4NSgyocTyUFKc6r+1LQ4HtiiKYk0irkLJtRaYL2FaSOOdJeKk1aSqwUkmlkqSH4vIUnFG/BoR2UlEDquTgCfNoSKy2Kc3X0RWiMi5PspEkkpkgonljfh5RVHcLyIX+J+VCK+yUaNHY7K81H+rhLvQG+1zJnlecGKJ5aEdf6Y4wsz3//+ZetelxWoG3KmBR/h/9dlvmecmFpNOLJU+V4rI/4kjwxoRWSQiR/qweFSH+e0FIrKdOBfDHBG5XUR+6MMmVlqJTDixjE9rtYh8x/+shDjcf1uflpjfRByxRMKI8oKiKB72anBi7SuRCSeWhxLg++LcBQv9/4fi1sSvkpnEWo07vSZWg//tvydaDYpkYtmJ6ctE5Fr/81oRWSAiR4nIY1JWh3P8b88TNw2kavAWEfmBjzPRalAkE0tESt7xc/y3qrrniMj6MpMo0xJUparB7xZFsSqrQYdMrDJ+Kk416jnrB4rIHiKy0sRZKSI7+zCRIM0u9N8TrwZFMrEUKpF+JSLXiSPHlIhsKyJPleCjEnE212IJTtF54hysV0RpTTQysaQ0OlwjIj/3P6s6+3Mpk2WNBDWov19VFMX9kzyFEyMTayYuiP7fR0Q2MP8vEpHntnkmI8PBLKXZDrjTLJNZSTiT3UKXxzwK7GnTyMgowZDrO540axKEUuhmjJ+Z57Ph7pHfsDK0PS7333WI8hsRt+gv21cBmVhlqDGui/9arf7UtlOJlUmVkQbhUI9NjZ01nVCD1r7awT6b4ZAlVgTcdq7lInKp/ynll1LpdJWI3D2Ugo0YMrEMvI2k6u9K/91qO/2v/J7CbF9FyMSaCSXI1f57nswkl7bbNUMp0QgiE2smVBpdLSJ/TIQjrt1WSyBfnsaJkIkVwai0O8StCBVJq8PlInJ9i/CJRiZWAt6AR5xxLpLe+XxtURSPiJTImOGRiZWGtsuv/bclzrQNy9M4aeRGSUN9Urf471Q73dAibOKRGyUNlUp3iFt/NUfCuVhzTZhItq+SyMRKQ8lyu4gsi34rxO12zsRqgUysBPzCv6IoirtF5AETpCRaLq1HjBOPTKxqqJ11q/+2R0TeWxTFirxxohqZWO1xa+K32xO/ZRhkYlVDJVZqkvmuKE5GhEys9rin5m8ZBplY7XFX4re8VKYNMrHaw05Eq6GeIluGwbzZLsAIQLfQW3tqxWwUZJSQJVZ7pNwJ2cXQBplY7aEHhMTXnmS0QCZWe6wVRyRLrLywrw0ysdpjSsqHgmTUQCZWNdZN3/iPiJNaj8jMiemMjPog3Jp6nNlTeIr/LXvdWyA3Tg3g7sx5vrizRi8qimKlWb6ckdEdsnTqHLnBasJLLRGRqSypMjIyMjIyMtrg/wMIrwPA3y+oaQAAAABJRU5ErkJggg=='

DEFAULT_SETTINGS = {
    "brightness": 100,      # master UI brightness %
    "dim_after": 1,         # minutes until dim
    "dim_percent": 80,      # how much darker when dimmed
    "off_after": 2,         # minutes until sleep
    "logo_on_sleep": True,  # show logo on black sleep screen
    "listening": True,      # wake when the wake word is said
    "wake_word": "Jarvis",
    "time_unit": "minutes",
    "controls": {
        "A0": [],
        "A1": ["13"],
        "A2": ["14"],
        "A3": ["15"],
        "dial": ["4", "5", "9", "12", "13", "14", "15", "17"],
        "button": ["meross"],
        "button2": [],
    },
    "button_presets": {
        "button": "",
        "button2": "",
    },
}

CONTROL_IDS = ("A0", "A1", "A2", "A3", "dial", "button", "button2")
CONTROL_LABELS = {
    "A0": "Slider 1",
    "A1": "Slider 2",
    "A2": "Slider 3",
    "A3": "Slider 4",
    "dial": "Dial",
    "button": "Button 1",
    "button2": "Button 2",
}
BUTTON_CONTROLS = ("button", "button2")
settings = dict(DEFAULT_SETTINGS)
settings_open = False
settings_page = 0  # 0 screen, 1 Jarvis and temperature
controls_armed = None  # last control moved while editing assignments
controls_ready_done = False  # after OK, the Jarvis circle says Done
logo_surf = None
settings_drag = None  # "brightness" | "dim_percent" | None
font_clock = pygame.font.Font(FONT, 64)

# Round Jarvis button in the gap under the living-room card.
JARVIS_CENTER = (46, 394)
JARVIS_R = 24
# Edit-controls only. Same height as Jarvis, on the right.
PRESET_LINK_BTN = pygame.Rect(214, 376, 92, 36)

# Hit targets rebuilt after WIDTH is known (panel imports already loaded).
SETTINGS_BTN = pygame.Rect(WIDTH - 34, 3, 30, 30)
SETTINGS_PANEL = pygame.Rect(10, 44, WIDTH - 20, HEIGHT - 104)
SETTINGS_CLOSE = pygame.Rect(SETTINGS_PANEL.right - 74, SETTINGS_PANEL.top + 10, 60, 34)


def clamp_settings(raw):
    """Validate and normalize settings. Sleep cannot be earlier than dim."""
    out = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        out.update({k: raw[k] for k in DEFAULT_SETTINGS if k in raw})
    out["brightness"] = int(max(10, min(100, int(out["brightness"]))))
    out["dim_after"] = int(max(1, min(30, int(out["dim_after"]))))
    out["dim_percent"] = int(max(50, min(95, int(out["dim_percent"]))))
    out["off_after"] = int(max(1, min(60, int(out["off_after"]))))
    if out["off_after"] <= out["dim_after"]:
        out["off_after"] = min(60, out["dim_after"] + 1)
    out["logo_on_sleep"] = bool(out["logo_on_sleep"])
    out["listening"] = bool(out["listening"])
    out["wake_word"] = clean_wake_word(out.get("wake_word"))
    out["time_unit"] = "minutes"
    raw_controls = raw.get("controls") if isinstance(raw, dict) else None
    out["controls"] = clean_controls(raw_controls)
    raw_presets = raw.get("button_presets") if isinstance(raw, dict) else None
    out["button_presets"] = clean_button_presets(raw_presets)
    return out


def clean_wake_word(raw):
    """Keep a short spoken wake word. Default is Jarvis."""
    text = raw if isinstance(raw, str) else ""
    parts = [part for part in text.replace("-", " ").split() if part.isalnum()]
    pretty = " ".join(part.capitalize() for part in parts[:3])
    if len(pretty) < 2:
        return "Jarvis"
    return pretty[:24]


def clean_button_presets(raw):
    out = {"button": "", "button2": ""}
    if isinstance(raw, dict):
        for key in BUTTON_CONTROLS:
            name = raw.get(key, "")
            out[key] = name if isinstance(name, str) else ""
    return out


def clean_controls(raw):
    """Keep valid light ids. The same light may sit on several controls."""
    defaults = DEFAULT_SETTINGS["controls"]
    if not isinstance(raw, dict):
        return {key: list(defaults[key]) for key in CONTROL_IDS}
    out = {}
    for key in CONTROL_IDS:
        items = raw.get(key, [])
        if not isinstance(items, list):
            items = []
        cleaned = []
        seen = set()
        for lid in items:
            lid = str(lid)
            if lid in seen:
                continue
            if lid == "meross" or lid.isdigit():
                cleaned.append(lid)
                seen.add(lid)
        out[key] = cleaned
    return out


def assigned_lights(control):
    return list(settings.get("controls", {}).get(control, []))


def assign_picked_lights():
    """Save the lights shown for the control that was just moved.

    A light that was tapped off is no longer driven by this control.
    Other controls keep their own lights.
    """
    if not controls_armed:
        return False
    picked = list(state.control_pick)
    controls = clean_controls(settings.get("controls"))
    controls[controls_armed] = list(dict.fromkeys(picked))
    set_setting("controls", controls)
    if controls_armed in BUTTON_CONTROLS:
        presets = clean_button_presets(settings.get("button_presets"))
        presets[controls_armed] = ""
        set_setting("button_presets", presets)
    return True


def note_control_move(name):
    """While editing, remember which physical control moved. True if edit mode ate it."""
    global controls_armed
    if not state.controls_edit:
        return False
    if controls_armed is None:
        # Lights tapped before the move stay selected, and the control's
        # current lights are shown so any of them can be tapped off.
        state.control_pick = list(dict.fromkeys(assigned_lights(name) + list(state.control_pick)))
    elif controls_armed != name:
        state.control_pick = list(assigned_lights(name))
    controls_armed = name
    if state.preset_pick and name in BUTTON_CONTROLS:
        state.pending_button_preset = (name, state.preset_pick)
        state.voice_line = f"{CONTROL_LABELS[name]} → {state.preset_pick}"
    else:
        state.voice_line = CONTROL_LABELS.get(name, name)
    state.voice_until = time.time() + 3
    return True


def begin_controls_edit():
    global settings_open, controls_armed, controls_ready_done
    settings_open = False
    state.controls_edit = True
    state.control_pick = []
    state.view = "home"
    state.selected = None
    state.presets_open = False
    close_maker_panel()
    controls_armed = None
    controls_ready_done = False
    state.preset_pick = ""
    state.pending_button_preset = None
    state.voice_line = "Select lights, then move a control"
    state.voice_until = time.time() + 5


def end_controls_edit():
    global controls_armed, controls_ready_done
    state.controls_edit = False
    state.control_pick = []
    controls_armed = None
    controls_ready_done = False
    state.preset_pick = ""
    state.pending_button_preset = None
    state.presets_open = False
    state.voice_line = ""
    state.voice_until = 0


def toggle_control_pick(lid):
    if lid in state.control_pick:
        state.control_pick.remove(lid)
    else:
        state.control_pick.append(lid)


def controls_confirm():
    """OK saves the current pick. With nothing selected, the button is Done."""
    global controls_armed, controls_ready_done, settings
    if state.pending_button_preset:
        control, preset = state.pending_button_preset
        presets = clean_button_presets(settings.get("button_presets"))
        presets[control] = preset
        controls = clean_controls(settings.get("controls"))
        controls[control] = []
        settings["button_presets"] = presets
        settings["controls"] = controls
        settings = clamp_settings(settings)
        save_settings()
        state.pending_button_preset = None
        state.preset_pick = ""
        state.presets_open = False
        state.control_pick = []
        controls_armed = None
        controls_ready_done = True
        state.voice_line = f"Saved {preset}"
        state.voice_until = time.time() + 4
        return
    if controls_ready_done and not state.control_pick and not controls_armed:
        end_controls_edit()
        return
    if not controls_armed:
        state.voice_line = "Move a slider, dial, or button"
        state.voice_until = time.time() + 3
        return
    assign_picked_lights()
    state.control_pick = []
    controls_armed = None
    controls_ready_done = True
    state.voice_line = "Saved. Pick more lights, or Done"
    state.voice_until = time.time() + 4


def edit_controls_button():
    pill = settings_pill()
    btn = pygame.Rect(0, 0, 200, 32)
    btn.centerx = SETTINGS_PANEL.centerx
    btn.bottom = pill.top - 10
    return btn


def dim_alpha():
    return int(round(settings["dim_percent"] * 255 / 100))


def load_settings():
    global settings
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict) and raw.get("time_unit") != "minutes":
            # Older builds stored dim and sleep in seconds.
            raw = dict(raw)
            raw["dim_after"] = max(1, int(round(int(raw.get("dim_after", 60)) / 60)))
            raw["off_after"] = max(1, int(round(int(raw.get("off_after", 120)) / 60)))
        settings = clamp_settings(raw)
        if isinstance(raw, dict):
            ctrl = raw.get("controls")
            if (
                not isinstance(ctrl, dict)
                or "button2" not in ctrl
                or "button_presets" not in raw
                or "wake_word" not in raw
            ):
                save_settings()
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        settings = clamp_settings({})
        save_settings()
    state.wake_word = settings.get("wake_word") or "Jarvis"


def save_settings():
    global settings
    settings = clamp_settings(settings)
    state.wake_word = settings.get("wake_word") or "Jarvis"
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
            f.write("\n")
    except OSError:
        pass


def ensure_logo_files():
    """Keep Ferdi_logo.svg / .png next to ui.py in sync with the bundled assets."""
    try:
        with open(LOGO_SVG_PATH, "w", encoding="utf-8") as f:
            f.write(LOGO_SVG_TEXT)
        with open(LOGO_PNG_PATH, "wb") as f:
            f.write(base64.b64decode(LOGO_PNG_B64))
    except OSError:
        pass


def _read_logo_surface():
    if not os.path.exists(LOGO_PNG_PATH):
        return None
    try:
        raw = pygame.image.load(LOGO_PNG_PATH)
    except pygame.error:
        return None
    try:
        return raw.convert_alpha()
    except pygame.error:
        return raw


def load_logo():
    global logo_surf
    ensure_logo_files()
    surf = _read_logo_surface()
    if surf is None:
        # Existing file may be missing or unreadable; rewrite from the
        # bundled logo and try once more. Do not persist logo_on_sleep=false.
        try:
            with open(LOGO_PNG_PATH, "wb") as f:
                f.write(base64.b64decode(LOGO_PNG_B64))
            surf = _read_logo_surface()
        except (OSError, ValueError):
            surf = None
    logo_surf = surf


def dim_after():
    return settings["dim_after"] * 60


def off_after():
    return settings["off_after"] * 60

# From the Hue hub: bedroom is the candles plus Moon, office is the two
# lights with "Office" in the name, and the remaining lamps are Living.
rooms = {
    "Office": {
        "rect": (20, 70, 130, 110),
        "ids": ["14", "15"],
        "dots": [(38, 58), (92, 58)],
        "spread": 10,
    },
    "Bedroom": {
        "rect": (170, 70, 130, 110),
        "ids": ["12", "13"],
        "dots": [(38, 58), (92, 58)],
        "spread": 8,
    },
    "Living": {
        "rect": (20, 200, 280, 160),
        # Top-right was Hue color lamp Window (id 5) — not used. Meross plug instead.
        "ids": ["4", "meross", "9", "17"],
        "dots": [(55, 58), (175, 58), (55, 118), (175, 118)],
        "spread": 22,
    },
}


def draw_settings_icon():
    """Simple gear in the top-right of the status bar."""
    cx, cy = SETTINGS_BTN.center
    color = ON_YELLOW if settings_open else TEXT_WHITE
    pygame.draw.circle(screen, color, (cx, cy), 9, 2)
    pygame.draw.circle(screen, color, (cx, cy), 3)
    for ang in range(0, 360, 45):
        rad = math.radians(ang)
        x1 = cx + int(math.cos(rad) * 6)
        y1 = cy + int(math.sin(rad) * 6)
        x2 = cx + int(math.cos(rad) * 11)
        y2 = cy + int(math.sin(rad) * 11)
        pygame.draw.line(screen, color, (x1, y1), (x2, y2), 2)


def draw_top_bar():
    pygame.draw.rect(screen, BAR, (0, 0, WIDTH, 36))
    pygame.draw.line(screen, LINE, (0, 36), (WIDTH, 36), 2)

    # Leave room on the right for the settings gear; shift mode chip left.
    preset_right = SETTINGS_BTN.left - 6

    if state.view in ("office", "bedroom", "living"):
        label = font_status.render("Status:", True, TEXT_GREY)
        screen.blit(label, (8, 8))
        word = "Online" if state.connected else "Offline"
        word_color = TEXT_GREEN if state.connected else OFFLINE
        conn = font_status.render(word, True, word_color)
        x = 8 + label.get_width() + 6
        screen.blit(conn, (x, 8))
        count = f"{state.online}/{state.total}" if state.connected else "—/—"
        lamps = font_status.render(count, True, TEXT_GREEN)
        used = x + conn.get_width() + 8
        screen.blit(lamps, (used, 8))
        preset_x = min(used + lamps.get_width() + 4, max(8, preset_right - 90))
        draw_active_preset(preset_x, preset_right)
        draw_settings_icon()
        return

    label_color = TEXT_GREEN if state.connected else OFFLINE
    label = font_status.render("Connection", True, label_color)
    screen.blit(label, (8, 8))

    count = f"{state.online}/{state.total}" if state.connected else "—"
    lamps = font_status.render(count, True, label_color)
    used = 8 + label.get_width() + 8
    screen.blit(lamps, (used, 8))
    preset_x = min(used + lamps.get_width() + 4, max(8, preset_right - 90))
    draw_active_preset(preset_x, preset_right)
    draw_settings_icon()


def draw_bottom_bar():
    y = HEIGHT - 50
    pygame.draw.rect(screen, BAR, (0, y, WIDTH, 50))
    pygame.draw.line(screen, LINE, (0, y), (WIDTH, y), 2)

    third = WIDTH // 3
    pygame.draw.line(screen, LINE, (third, y), (third, HEIGHT), 1)
    pygame.draw.line(screen, LINE, (third * 2, y), (third * 2, HEIGHT), 1)

    cx = third // 2
    # Pencil: this tab makes and edits presets. Jarvis opens the ones already saved.
    pygame.draw.line(screen, TEXT_WHITE, (cx - 8, y + 36), (cx + 8, y + 16), 2)
    pygame.draw.polygon(screen, TEXT_WHITE, [(cx + 8, y + 16), (cx + 14, y + 14), (cx + 10, y + 22)])
    pygame.draw.line(screen, TEXT_WHITE, (cx - 10, y + 38), (cx - 4, y + 34), 2)

    cx = third + third // 2
    pygame.draw.polygon(screen, TEXT_WHITE, [(cx, y + 14), (cx - 14, y + 28), (cx + 14, y + 28)])
    pygame.draw.rect(screen, TEXT_WHITE, (cx - 8, y + 28, 16, 12))

    cx = third * 2 + third // 2
    pygame.draw.circle(screen, (220, 60, 60), (cx, y + 25), 12, 2)
    pygame.draw.line(screen, (220, 60, 60), (cx, y + 16), (cx, y + 22), 2)


def draw_rooms():
    for name, data in rooms.items():
        x, y, w, h = data["rect"]
        pygame.draw.rect(screen, ROOM_BORDER, (x, y, w, h), 2, border_radius=6)
        label = font_room.render(name, True, TEXT_WHITE)
        screen.blit(label, (x + 8, y + 6))
        for lid, (lx, ly) in zip(data["ids"], data["dots"]):
            center = (x + lx, y + ly)
            if lid == "meross":
                draw_meross_plug(center, 9, spread=data["spread"], label=True)
            else:
                draw_lamp(lid, center, data["spread"])


def hue_wheel(radius):
    """A ring of hues. Built once and reused."""
    cached = _WHEEL.get(radius)
    if cached is not None:
        return cached
    size = radius * 2
    image = pygame.Surface((size, size), pygame.SRCALPHA)
    inner = radius * 0.42
    for py in range(size):
        for px in range(size):
            dx = px - radius + 0.5
            dy = py - radius + 0.5
            dist = math.hypot(dx, dy)
            if inner <= dist <= radius:
                frac = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
                red, green, blue = colorsys.hsv_to_rgb(frac, 1, 1)
                image.set_at((px, py), (int(red * 255), int(green * 255), int(blue * 255), 255))
    _WHEEL[radius] = image
    return image


def menu_layout(lid):
    """Stack only the controls this lamp actually supports. The lamp sits under them."""
    caps = state.light_caps.get(lid, {"on": True, "bri": True, "color": False})
    y = 126
    layout = {"power": None, "slider": None, "colors": [], "wheel": None, "lamp": (160, 420)}
    if caps.get("on"):
        layout["power"] = pygame.Rect(32, y, 256, 40)
        y += 52
    if caps.get("bri"):
        layout["slider"] = pygame.Rect(32, y + 14, 220, 28)
        y += 54
    if caps.get("color"):
        radius = 64
        center = (40 + radius, y + 6 + radius)
        layout["wheel"] = (center[0], center[1], radius)
        preset_x = 268
        for index, (hue, rgb) in enumerate(HUE_COLORS):
            spots_y = center[1] - 48 + index * 32
            layout["colors"].append((preset_x, spots_y, hue, rgb))
        y = center[1] + radius + 10
    layout["lamp"] = (160, min(y + 20, 452))
    return layout


def draw_menu():
    layout = menu_layout(state.selected)
    bottom = layout["lamp"][1] + 36
    panel = pygame.Rect(MENU.x, MENU.y, MENU.w, max(120, bottom - MENU.y))
    pygame.draw.rect(screen, (8, 10, 16), panel)
    pygame.draw.rect(screen, ROOM_BORDER, panel, 2, border_radius=8)
    name = state.light_names.get(state.selected, "Lamp")
    title = font_room.render(name[:16], True, TEXT_WHITE)
    screen.blit(title, (MENU.x + 12, MENU.y + 12))
    pygame.draw.rect(screen, (60, 64, 78), CLOSE, border_radius=6)
    close = font_bri.render("Close", True, TEXT_WHITE)
    screen.blit(close, (CLOSE.centerx - close.get_width() // 2, CLOSE.y + 6))

    on = state.light_state.get(state.selected, (False, 0, None))[0]
    power_rect = layout["power"]
    if power_rect:
        pygame.draw.rect(screen, TEXT_GREEN if on else (70, 40, 40), power_rect, border_radius=6)
        power = font_room.render("On" if on else "Off", True, (20, 20, 20) if on else TEXT_WHITE)
        screen.blit(power, (power_rect.centerx - power.get_width() // 2, power_rect.y + 8))

    slider = layout["slider"]
    if slider:
        screen.blit(font_bri.render("Brightness", True, TEXT_GREY), (slider.x, slider.y - 16))
        pygame.draw.rect(screen, (50, 54, 64), slider, border_radius=6)
        fill = max(8, int(slider.w * (state.menu_bri / 254)))
        pygame.draw.rect(screen, ON_YELLOW, (slider.x, slider.y, fill, slider.h), border_radius=6)
        shown = int(round(state.menu_bri / 254 * 100))
        pct = font_bri.render("off" if not on or shown == 0 else str(shown), True, TEXT_WHITE)
        screen.blit(pct, (slider.right + 6, slider.y + 6))

    wheel = layout["wheel"]
    if wheel:
        cx, cy, radius = wheel
        image = hue_wheel(radius)
        screen.blit(image, (cx - radius, cy - radius))
        current = state.light_state.get(state.selected, (False, 0, None))[2]
        if current:
            frac = colorsys.rgb_to_hsv(*(channel / 255 for channel in current))[0]
            angle = frac * 2 * math.pi
            mark = (
                int(cx + math.cos(angle) * (radius - 10)),
                int(cy + math.sin(angle) * (radius - 10)),
            )
            pygame.draw.circle(screen, TEXT_WHITE, mark, 5)
            pygame.draw.circle(screen, (20, 20, 20), mark, 5, 1)

    for cx, cy, _hue, rgb in layout["colors"]:
        pygame.draw.circle(screen, rgb, (cx, cy), 9)
        pygame.draw.circle(screen, TEXT_WHITE, (cx, cy), 9, 1)

    draw_lamp(state.selected, layout["lamp"], 16)


def settings_pill():
    """Pill at the bottom of Settings. Left is the screen, right is Jarvis."""
    pill = pygame.Rect(0, 0, 176, 28)
    pill.centerx = SETTINGS_PANEL.centerx
    pill.bottom = SETTINGS_PANEL.bottom - 12
    return pill


def pi_temperature():
    try:
        milli = int(open("/sys/class/thermal/thermal_zone0/temp", encoding="ascii").read().strip())
    except (OSError, ValueError):
        return None
    return milli / 1000.0


def settings_rows():
    """Even vertical rhythm and shared left/right edges for the 3.5" panel."""
    panel = SETTINGS_PANEL
    margin = 16
    x = panel.x + margin
    w = panel.w - margin * 2
    header_h = 48
    content_top = panel.y + header_h
    content_bottom = settings_pill().top - 8
    if settings_page == 1:
        content_bottom = edit_controls_button().top - 8
    rows = {}

    if settings_page == 0:
        # Labels sit on their own line; controls start below them with a gap
        # so 18px type, 24px knobs, and the sleep toggle do not collide.
        label_gap = 24
        ctrl_h = 18
        btn_w = 44
        btn_h = 26
        tog_w, tog_h = 70, 28
        n_rows = 5
        row_h = (content_bottom - content_top) // n_rows

        def add_toggle(key, label, y0):
            rows[key] = {
                "label": label,
                "kind": "toggle",
                "rect": pygame.Rect(
                    x + w - tog_w,
                    y0 + label_gap + (btn_h - tog_h) // 2,
                    tog_w,
                    tog_h,
                ),
                "value": settings[key],
                "y": y0,
            }

        def row_y(i):
            return content_top + i * row_h

        y0 = row_y(0)
        rows["brightness"] = {
            "label": "Brightness",
            "kind": "slider",
            "rect": pygame.Rect(x, y0 + label_gap, w, ctrl_h),
            "value": settings["brightness"],
            "vmin": 10,
            "vmax": 100,
            "fmt": lambda v: f"{v}%",
            "y": y0,
        }
        y0 = row_y(1)
        rows["dim_after"] = {
            "label": "Dim after",
            "kind": "stepper",
            "minus": pygame.Rect(x, y0 + label_gap, btn_w, btn_h),
            "plus": pygame.Rect(x + w - btn_w, y0 + label_gap, btn_w, btn_h),
            "value": settings["dim_after"],
            "fmt": lambda v: f"{v} min",
            "y": y0,
        }
        y0 = row_y(2)
        rows["dim_percent"] = {
            "label": "Dim amount",
            "kind": "slider",
            "rect": pygame.Rect(x, y0 + label_gap, w, ctrl_h),
            "value": settings["dim_percent"],
            "vmin": 50,
            "vmax": 95,
            "fmt": lambda v: f"{v}%",
            "y": y0,
        }
        y0 = row_y(3)
        rows["off_after"] = {
            "label": "Sleep after",
            "kind": "stepper",
            "minus": pygame.Rect(x, y0 + label_gap, btn_w, btn_h),
            "plus": pygame.Rect(x + w - btn_w, y0 + label_gap, btn_w, btn_h),
            "value": settings["off_after"],
            "fmt": lambda v: f"{v} min",
            "y": y0,
        }
        add_toggle("logo_on_sleep", "Logo on sleep", row_y(4))
        return rows

    label_gap = 14
    btn_h = 28
    tog_w, tog_h = 70, 26
    row_h = max(48, (content_bottom - content_top) // 3)
    y0 = content_top
    wake_text = settings.get("wake_word") or "Jarvis"
    label_w = font_status.size("Wake word")[0]
    pen = pygame.Rect(panel.x + 16 + label_w + 8, y0, 22, 22)
    rows["wake"] = {
        "label": "Wake word",
        "kind": "wake",
        "text": wake_text,
        "pen": pen,
        "y": y0,
    }
    rows["listening"] = {
        "label": "Listening",
        "kind": "toggle",
        "rect": pygame.Rect(x + w - tog_w, y0 + row_h + label_gap + (btn_h - tog_h) // 2, tog_w, tog_h),
        "value": settings["listening"],
        "y": y0 + row_h,
    }
    temp = pi_temperature()
    rows["temp"] = {
        "label": "Pi temperature",
        "kind": "info",
        "text": f"{temp:.1f}°C" if temp is not None else "—",
        "y": y0 + row_h * 2,
    }
    return rows


def _draw_pen_icon(btn, color):
    """Small pencil beside the wake word."""
    x, y = btn.x, btn.y
    pygame.draw.line(screen, color, (x + 4, y + 17), (x + 16, y + 5), 2)
    pygame.draw.polygon(screen, color, [(x + 16, y + 5), (x + 20, y + 3), (x + 18, y + 9)])
    pygame.draw.line(screen, color, (x + 3, y + 19), (x + 8, y + 16), 2)


def _draw_step_glyph(btn, glyph):
    """Identical − / + marks so both buttons match in size and contrast."""
    cx, cy = btn.center
    arm = 10
    thick = 3
    # horizontal bar (both glyphs)
    pygame.draw.rect(screen, TEXT_WHITE, (cx - arm, cy - thick // 2, arm * 2, thick))
    if glyph == "+":
        pygame.draw.rect(screen, TEXT_WHITE, (cx - thick // 2, cy - arm, thick, arm * 2))


def draw_settings_panel():
    panel = SETTINGS_PANEL
    pygame.draw.rect(screen, BAR, panel, border_radius=10)
    pygame.draw.rect(screen, LINE, panel, 2, border_radius=10)

    close = SETTINGS_CLOSE
    # Dark fill + border so Close stays readable against the panel
    pygame.draw.rect(screen, BG, close, border_radius=8)
    pygame.draw.rect(screen, LINE, close, 2, border_radius=8)
    x_label = font_status.render("Close", True, TEXT_WHITE)
    screen.blit(
        x_label,
        (close.centerx - x_label.get_width() // 2, close.centery - x_label.get_height() // 2),
    )

    title = font_room.render("Settings", True, TEXT_WHITE)
    screen.blit(title, (panel.x + 16, close.centery - title.get_height() // 2))

    rows = settings_rows()
    right_edge = panel.x + panel.w - 16
    for key, row in rows.items():
        label = font_status.render(row["label"], True, TEXT_GREY)
        screen.blit(label, (panel.x + 16, row["y"] + 2))
        if row["kind"] == "slider":
            track = row["rect"]
            pygame.draw.rect(screen, LINE, track, border_radius=8)
            t = (row["value"] - row["vmin"]) / max(1, row["vmax"] - row["vmin"])
            fill_w = max(8, int(track.w * t))
            fill = pygame.Rect(track.x, track.y, fill_w, track.h)
            pygame.draw.rect(screen, TEXT_GREEN, fill, border_radius=8)
            knob_x = track.x + fill_w
            pygame.draw.circle(screen, TEXT_WHITE, (knob_x, track.centery), 10)
            val = font_status.render(row["fmt"](row["value"]), True, TEXT_WHITE)
            screen.blit(val, (right_edge - val.get_width(), row["y"] + 2))
        elif row["kind"] == "stepper":
            for btn, glyph in ((row["minus"], "-"), (row["plus"], "+")):
                pygame.draw.rect(screen, LINE, btn, border_radius=8)
                pygame.draw.rect(screen, TEXT_WHITE, btn, 1, border_radius=8)
                _draw_step_glyph(btn, glyph)
            mid = font_room.render(row["fmt"](row["value"]), True, TEXT_WHITE)
            mid_x = (row["minus"].right + row["plus"].left) // 2 - mid.get_width() // 2
            screen.blit(mid, (mid_x, row["minus"].centery - mid.get_height() // 2))
        elif row["kind"] == "toggle":
            on = row["value"]
            tog = row["rect"]
            pygame.draw.rect(screen, TEXT_GREEN if on else LINE, tog, border_radius=17)
            pygame.draw.rect(screen, TEXT_WHITE, tog, 1, border_radius=17)
            knob = pygame.Rect(0, 0, 28, 28)
            knob.centery = tog.centery
            knob.centerx = tog.right - 18 if on else tog.left + 18
            pygame.draw.rect(screen, TEXT_WHITE, knob, border_radius=14)
            word = font_status.render("ON" if on else "OFF", True, TEXT_WHITE)
            screen.blit(word, (tog.left - word.get_width() - 8, tog.centery - word.get_height() // 2))
        elif row["kind"] == "info":
            val = font_room.render(row["text"], True, TEXT_WHITE)
            screen.blit(val, (right_edge - val.get_width(), row["y"] + 16))
        elif row["kind"] == "wake":
            val = font_room.render(row["text"], True, TEXT_WHITE)
            screen.blit(val, (right_edge - val.get_width(), row["y"] + 16))
            _draw_pen_icon(row["pen"], ON_YELLOW if state.voice_mode == "wake_word" else TEXT_WHITE)

    pill = settings_pill()
    pygame.draw.rect(screen, (40, 44, 54), pill, border_radius=14)
    thumb = pygame.Rect(pill.x + 2, pill.y + 2, pill.w // 2 - 4, pill.h - 4)
    if settings_page == 1:
        thumb.x = pill.centerx + 2
    pygame.draw.rect(screen, TEXT_GREEN, thumb, border_radius=12)
    left = font_bri.render("Screen", True, (20, 24, 20) if settings_page == 0 else TEXT_GREY)
    right = font_bri.render("Jarvis", True, (20, 24, 20) if settings_page == 1 else TEXT_GREY)
    screen.blit(left, (pill.x + pill.w // 4 - left.get_width() // 2, pill.centery - left.get_height() // 2))
    screen.blit(right, (pill.x + pill.w * 3 // 4 - right.get_width() // 2, pill.centery - right.get_height() // 2))
    if settings_page == 1:
        btn = edit_controls_button()
        pygame.draw.rect(screen, (28, 48, 40), btn, border_radius=8)
        pygame.draw.rect(screen, TEXT_GREEN, btn, 2, border_radius=8)
        label = font_status.render("Edit controls", True, TEXT_WHITE)
        screen.blit(label, (btn.centerx - label.get_width() // 2, btn.centery - label.get_height() // 2))


SLEEP_JARVIS = (160, 404)
SLEEP_JARVIS_R = 28
START_JARVIS = (160, 240)
START_JARVIS_R = 48
standby_kind = "startup"  # "startup" or "sleep"


def standby_jarvis():
    if standby_kind == "startup":
        return START_JARVIS, START_JARVIS_R
    return SLEEP_JARVIS, SLEEP_JARVIS_R


def draw_sleep_screen():
    screen.fill((0, 0, 0))
    clock = font_clock.render(time.strftime("%H:%M"), True, TEXT_WHITE)
    show_logo = bool(settings.get("logo_on_sleep")) and logo_surf is not None
    if not show_logo:
        screen.blit(
            clock,
            (WIDTH // 2 - clock.get_width() // 2, 72),
        )
    else:
        screen.blit(clock, (WIDTH // 2 - clock.get_width() // 2, 36))
        surf = logo_surf
        max_h = int(HEIGHT * 0.28)
        max_w = int(WIDTH * 0.52)
        sw, sh = surf.get_width(), surf.get_height()
        scale = min(max_w / sw, max_h / sh)
        size = (max(1, int(sw * scale)), max(1, int(sh * scale)))
        scaled = pygame.transform.smoothscale(surf, size)
        rect = scaled.get_rect()
        rect.midtop = (WIDTH // 2, 36 + clock.get_height() + 18)
        screen.blit(scaled, rect)
        quote = font_bri.render("The light you meant.", True, TEXT_GREY)
        screen.blit(quote, (WIDTH // 2 - quote.get_width() // 2, rect.bottom + 16))
    draw_jarvis(SLEEP_JARVIS, SLEEP_JARVIS_R, "Jarvis")


def draw_startup_screen():
    """Boot screen. Only Jarvis is shown until he is tapped or a start phrase is heard."""
    screen.fill(BG)
    draw_jarvis(START_JARVIS, START_JARVIS_R, "Jarvis")


def apply_brightness_overlay():
    bri = settings["brightness"]
    if bri >= 100:
        return
    alpha = int(round((100 - bri) * 255 / 100))
    if alpha <= 0:
        return
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, alpha))
    screen.blit(overlay, (0, 0))


def _note_lines(text, max_width):
    """Wrap a short reply so the pill stays beside Jarvis."""
    words = (text or "").split()
    if not words:
        return [""]
    lines = []
    current = ""
    leftover = False
    for word in words:
        trial = word if not current else current + " " + word
        if font_bri.size(trial)[0] <= max_width:
            current = trial
            continue
        if current:
            lines.append(current)
        current = word
        if len(lines) == 2:
            leftover = True
            break
    if not leftover and current and len(lines) < 2:
        lines.append(current)
    elif leftover or (current and len(lines) >= 2):
        last = lines[-1] if lines else current
        clipped = last
        while clipped and font_bri.size(clipped + "…")[0] > max_width:
            clipped = clipped[:-1]
        if lines:
            lines[-1] = (clipped + "…") if clipped else "…"
        else:
            lines = [(clipped + "…") if clipped else "…"]
    return lines[:2] or [""]


def draw_voice_note(y=None):
    """iMessage-style pill beside Jarvis. Stays off the home floor plan."""
    if not state.voice_line or time.time() > state.voice_until:
        return
    if y is not None:
        label = font_bri.render(state.voice_line, True, TEXT_WHITE)
        width = min(WIDTH - 24, label.get_width() + 20)
        height = label.get_height() + 14
        rect = pygame.Rect((WIDTH - width) // 2, y, width, height)
        pygame.draw.rect(screen, (10, 132, 255), rect, border_radius=height // 2)
        screen.blit(label, (rect.centerx - label.get_width() // 2, rect.centery - label.get_height() // 2))
        return

    beside_jarvis = (not settings_open) and (
        (not state.console_awake) or state.controls_edit or state.view == "home"
    )
    if settings_open:
        # Settings covers Jarvis; keep the prompt on the status bar.
        left = 8
        max_right = SETTINGS_BTN.left - 6
    elif not state.console_awake:
        (cx, _cy), radius = standby_jarvis()
        left = 12
        max_right = WIDTH - 12
    elif beside_jarvis:
        left = JARVIS_CENTER[0] + JARVIS_R + 12
        max_right = WIDTH - 8
    else:
        # Room plans fill the lower screen; keep the pill under the status bar.
        left = 12
        max_right = WIDTH - 8
    max_text = max_right - left - 20
    lines = _note_lines(state.voice_line, max_text)
    labels = [font_bri.render(line, True, TEXT_WHITE) for line in lines]
    text_w = max(label.get_width() for label in labels)
    text_h = sum(label.get_height() for label in labels) + (4 if len(labels) > 1 else 0)
    width = min(max_right - left, text_w + 22)
    height = text_h + 12
    if settings_open:
        rect = pygame.Rect(left, max(2, (36 - height) // 2), width, height)
    elif not state.console_awake:
        (_cx, cy), radius = standby_jarvis()
        # Keep the pill off Jarvis. Startup hints sit under him, so the pill goes above.
        top = cy - radius - 18 - height
        if top < 120 and standby_kind == "startup":
            top = 128
        if top < 8:
            top = 8
        rect = pygame.Rect((WIDTH - width) // 2, top, width, height)
    elif beside_jarvis:
        top = JARVIS_CENTER[1] - height // 2
        # Home cards end at y=360; the bottom bar starts at HEIGHT-50.
        floor = 362
        ceiling = HEIGHT - 52
        if top < floor:
            top = floor
        if top + height > ceiling:
            top = max(floor, ceiling - height)
        rect = pygame.Rect(left, top, width, height)
    else:
        rect = pygame.Rect(WIDTH - 8 - width, 42, width, height)
    pygame.draw.rect(screen, (10, 132, 255), rect, border_radius=height // 2)
    ty = rect.centery - text_h // 2
    for label in labels:
        screen.blit(label, (rect.x + 12, ty))
        ty += label.get_height() + 4


def draw_jarvis(center=None, radius=None, word=None):
    """Slow orbit when idle, quicker and wider while someone is speaking."""
    cx, cy = JARVIS_CENTER if center is None else center
    radius = JARVIS_R if radius is None else radius
    energy = max(0.0, min(1.0, state.voice_energy))
    now = time.time()
    spin = now * (1.15 + energy * 3.4)
    pulse = 0.5 + 0.5 * math.sin(now * (2.2 + energy * 5.5))
    glow_r = radius + 8 + int(pulse * 2 + energy * 6)
    size = glow_r * 2 + 4
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    mid = size // 2
    pygame.draw.circle(glow, (40, 130, 255, int(24 + pulse * 28 + energy * 55)), (mid, mid), glow_r)
    pygame.draw.circle(glow, (18, 36, 58, 230), (mid, mid), radius - 2)
    screen.blit(glow, (cx - mid, cy - mid))
    ring = pygame.Rect(cx - radius, cy - radius, radius * 2, radius * 2)
    arc = (170, 225, 255) if energy > 0.35 else (110, 180, 230)
    for index in range(3):
        start = spin + index * 2.094
        pygame.draw.arc(screen, arc, ring, start, start + 0.7 + energy * 0.5, 2)
    inner = radius - 8
    inner_box = pygame.Rect(cx - inner, cy - inner, inner * 2, inner * 2)
    for index in range(2):
        start = -spin * 1.5 + index * math.pi
        pygame.draw.arc(screen, (70, 150, 210), inner_box, start, start + 0.85, 2)
    for index in range(1 + int(energy > 0.3)):
        angle = spin * (1.7 + energy * 1.6) + index * math.pi
        orbit = radius + 1 + int(energy * 3)
        dot = (
            cx + int(math.cos(angle) * orbit),
            cy + int(math.sin(angle) * orbit),
        )
        pygame.draw.circle(screen, (230, 250, 255), dot, 2 + int(energy * 2))
    if word is None:
        if state.controls_edit:
            waiting = state.pending_button_preset or state.control_pick or controls_armed
            word = "Done" if controls_ready_done and not waiting else "OK"
        else:
            word = "Jarvis"
    label = font_bri.render(word, True, TEXT_WHITE)
    screen.blit(label, (cx - label.get_width() // 2, cy - label.get_height() // 2))


def draw_preset_link_button():
    btn = PRESET_LINK_BTN
    pygame.draw.rect(screen, (28, 40, 56), btn, border_radius=8)
    pygame.draw.rect(screen, TEXT_GREEN if state.preset_pick else (110, 180, 230), btn, 2, border_radius=8)
    label = font_bri.render("Presets", True, TEXT_WHITE)
    screen.blit(label, (btn.centerx - label.get_width() // 2, btn.centery - label.get_height() // 2))


def draw_control_picks():
    """Yellow rings are already drawn on Hue lamps. Mark the Meross plug too."""
    if "meross" not in state.control_pick:
        return
    centers = []
    if state.view == "home":
        living = rooms["Living"]
        x, y, _w, _h = living["rect"]
        for lid, (lx, ly) in zip(living["ids"], living["dots"]):
            if lid == "meross":
                centers.append((x + lx, y + ly))
    elif state.view == "living":
        centers.append(living_outline_centers()[3])
    for center in centers:
        pygame.draw.circle(screen, ON_YELLOW, center, 16, 2)


def handle_controls_tap(px, py):
    """Edit-controls mode: pick lights, confirm with OK or Done."""
    if PRESET_LINK_BTN.collidepoint(px, py):
        state.presets_open = not state.presets_open
        if state.presets_open:
            refresh_presets()
            state.voice_line = "Tap a preset, then a button"
            state.voice_until = time.time() + 4
        return
    if state.presets_open:
        name = preset_at(px, py)
        if name:
            state.preset_pick = name
            state.voice_line = f"{name}: press a button"
            state.voice_until = time.time() + 4
        return
    if jarvis_hit(px, py):
        controls_confirm()
        return
    button = bottom_button(px, py)
    if button == "house":
        state.view = "home"
        return
    if button in ("star", "power"):
        return
    if state.view == "office":
        lid = nearest_lamp(px, py, OFFICE_DOTS)
        if lid:
            toggle_control_pick(lid)
        return
    if state.view == "bedroom":
        lid = nearest_lamp(px, py, BEDROOM_DOTS)
        if lid:
            toggle_control_pick(lid)
        return
    if state.view == "living":
        plug_center = living_outline_centers()[3]
        if (px - plug_center[0]) ** 2 + (py - plug_center[1]) ** 2 <= (MEROSS_RADIUS + 14) ** 2:
            toggle_control_pick("meross")
            return
        lid = nearest_lamp(px, py, LIVING_DOTS)
        if lid:
            toggle_control_pick(lid)
        return
    lid = lamp_at(px, py)
    if lid:
        toggle_control_pick(lid)
        return
    if pygame.Rect(rooms["Office"]["rect"]).collidepoint(px, py):
        state.view = "office"
        return
    if pygame.Rect(rooms["Bedroom"]["rect"]).collidepoint(px, py):
        state.view = "bedroom"
        return
    if pygame.Rect(rooms["Living"]["rect"]).collidepoint(px, py):
        state.view = "living"


def jarvis_hit(px, py):
    dx = px - JARVIS_CENTER[0]
    dy = py - JARVIS_CENTER[1]
    return dx * dx + dy * dy <= (JARVIS_R + 8) ** 2


def standby_jarvis_hit(px, py):
    (cx, cy), radius = standby_jarvis()
    dx = px - cx
    dy = py - cy
    return dx * dx + dy * dy <= (radius + 10) ** 2


def enter_console():
    """Leave startup or sleep and show the full light console."""
    global last_activity, screen_state, settings_open
    state.console_awake = True
    state.start_request = False
    screen_state = "on"
    last_activity = time.time()
    settings_open = False
    state.view = "home"
    state.voice_line = ""
    state.voice_until = 0
    print("Console 1 started.", flush=True)


def enter_sleep():
    """Clock and logo, with Jarvis waiting for a tap or a start phrase."""
    global screen_state, settings_open, standby_kind
    state.console_awake = False
    state.start_request = False
    standby_kind = "sleep"
    screen_state = "off"
    settings_open = False
    state.selected = None
    state.presets_open = False
    state.controls_edit = False
    state.control_pick = []
    close_maker_panel()


def draw():
    state.voice_energy *= 0.96
    if not state.console_awake:
        if standby_kind == "startup":
            draw_startup_screen()
        else:
            draw_sleep_screen()
        draw_voice_note()
        draw_shutdown_confirm()
        present()
        return
    if screen_state == "off":
        draw_sleep_screen()
        draw_voice_note()
        draw_shutdown_confirm()
        present()
        return

    screen.fill(BG)
    draw_top_bar()
    if state.view == "office":
        draw_office()
    elif state.view == "bedroom":
        draw_bedroom()
    elif state.view == "living":
        draw_living()
    else:
        draw_rooms()
    if state.controls_edit:
        draw_control_picks()
    if state.view == "home" or state.controls_edit:
        draw_jarvis()
    draw_bottom_bar()
    if state.selected and not settings_open:
        draw_menu()
    if not settings_open:
        draw_maker()
    if state.presets_open and not settings_open:
        draw_preset_menu()
    if state.controls_edit and not settings_open:
        draw_preset_link_button()
    if not settings_open:
        draw_maker_banner()
    if settings_open:
        draw_settings_panel()
    draw_press()
    apply_brightness_overlay()
    if screen_state == "dim":
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, dim_alpha()))
        screen.blit(dim, (0, 0))
    draw_voice_note()
    draw_shutdown_confirm()
    present()


def hide_cursor():
    """The console text cursor is drawn on top of this panel."""
    os.system("sudo -n sh -c 'echo 0 > /sys/class/graphics/fbcon/cursor_blink' 2>/dev/null")
    os.system("sudo -n sh -c 'setterm -cursor off < /dev/tty1 > /dev/tty1' 2>/dev/null")


def find_touch():
    for name in os.listdir("/sys/class/input"):
        if not name.startswith("event"):
            continue
        path = f"/sys/class/input/{name}/device/name"
        try:
            if open(path).read().strip() == "ADS7846 Touchscreen":
                return f"/dev/input/{name}"
        except OSError:
            continue
    return None


def ui_point(raw_x, raw_y):
    """Map the touch chip onto the portrait picture.

    The chip is not rotated with the framebuffer. Its X axis runs along the
    framebuffer's short side, and its Y axis along the long side. 0 and 4095
    sit past the glass, so the usable range is inset.
    """
    def span(raw, low, high, length):
        unit = (raw - low) / (high - low)
        unit = min(1.0, max(0.0, unit))
        return unit * (length - 1)

    fb_x = span(4095 - raw_y, 200, 3900, FB_W)
    fb_y = span(raw_x, 200, 3900, FB_H)
    # The picture is rotated 270 degrees into the framebuffer.
    return int(fb_y), int(HEIGHT - 1 - fb_x)


def bottom_button(px, py):
    if py < HEIGHT - 50:
        return None
    if px < WIDTH // 3:
        return "star"
    if px < (WIDTH // 3) * 2:
        return "house"
    return "power"


def nearest_lamp(px, py, dots):
    nearest = None
    nearest_d = 36 ** 2
    for lid, (lx, ly) in dots.items():
        distance = (px - lx) ** 2 + (py - ly) ** 2
        if distance <= nearest_d:
            nearest = lid
            nearest_d = distance
    return nearest


def lamp_at(px, py):
    nearest = None
    nearest_d = 36 ** 2
    for data in rooms.values():
        x, y, _w, _h = data["rect"]
        for lid, (lx, ly) in zip(data["ids"], data["dots"]):
            distance = (px - (x + lx)) ** 2 + (py - (y + ly)) ** 2
            if distance <= nearest_d:
                nearest = lid
                nearest_d = distance
    return nearest


def set_setting(key, value):
    global settings
    settings[key] = value
    settings = clamp_settings(settings)
    save_settings()


def begin_wake_edit():
    """Listen for a new wake word. Works even if Listening is off."""
    state.voice_mode = "wake_word"
    state.wake_heard = ""
    state.voice_line = "Say the new wake word"
    state.voice_until = time.time() + 12


def poll_spoken_wake():
    if not state.wake_heard:
        return
    heard = clean_wake_word(state.wake_heard)
    state.wake_heard = ""
    state.voice_mode = ""
    set_setting("wake_word", heard)
    state.voice_line = f"Wake word: {heard}"
    state.voice_until = time.time() + 4


def apply_settings_slider(key, px):
    rows = settings_rows()
    row = rows[key]
    track = row["rect"]
    ratio = (px - track.x) / max(1, track.w)
    value = int(round(row["vmin"] + ratio * (row["vmax"] - row["vmin"])))
    set_setting(key, value)


def handle_settings_tap(px, py):
    global settings_open, settings_drag, settings_page
    pill = settings_pill()
    if pill.collidepoint(px, py):
        settings_page = 0 if px < pill.centerx else 1
        settings_drag = None
        return True
    if settings_page == 1 and edit_controls_button().collidepoint(px, py):
        begin_controls_edit()
        return True
    if SETTINGS_CLOSE.inflate(8, 8).collidepoint(px, py) or not SETTINGS_PANEL.collidepoint(px, py):
        settings_open = False
        settings_drag = None
        return True
    rows = settings_rows()
    wake = rows.get("wake")
    if wake and wake.get("pen") and wake["pen"].inflate(12, 12).collidepoint(px, py):
        begin_wake_edit()
        return True
    for key, row in rows.items():
        if row["kind"] == "slider" and row["rect"].inflate(0, 16).collidepoint(px, py):
            settings_drag = key
            apply_settings_slider(key, px)
            return True
        if row["kind"] == "stepper":
            step = 1
            if row["minus"].collidepoint(px, py):
                set_setting(key, row["value"] - step)
                return True
            if row["plus"].collidepoint(px, py):
                set_setting(key, row["value"] + step)
                return True
        if row["kind"] == "toggle" and row["rect"].inflate(8, 8).collidepoint(px, py):
            set_setting(key, not row["value"])
            return True
    return True


def shutdown_cancel_rect():
    return pygame.Rect(28, 268, 120, 44)


def shutdown_ok_rect():
    return pygame.Rect(172, 268, 120, 44)


def ask_shutdown():
    """The screen power button asks first. Confirm starts the shutdown."""
    global confirm_shutdown
    if shutting_down:
        return
    confirm_shutdown = True


def cancel_shutdown():
    global confirm_shutdown
    confirm_shutdown = False


def draw_shutdown_confirm():
    if not confirm_shutdown:
        return
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 180))
    screen.blit(shade, (0, 0))
    panel = pygame.Rect(16, 150, WIDTH - 32, 190)
    pygame.draw.rect(screen, (25, 28, 38), panel, border_radius=10)
    pygame.draw.rect(screen, LINE, panel, 2, border_radius=10)
    title = font_room.render("Shut down?", True, TEXT_WHITE)
    screen.blit(title, (panel.centerx - title.get_width() // 2, panel.y + 28))
    note = font_bri.render("The console will turn off.", True, TEXT_GREY)
    screen.blit(note, (panel.centerx - note.get_width() // 2, panel.y + 62))
    cancel = shutdown_cancel_rect()
    ok = shutdown_ok_rect()
    pygame.draw.rect(screen, (60, 64, 78), cancel, border_radius=8)
    pygame.draw.rect(screen, (220, 60, 60), ok, border_radius=8)
    cancel_label = font_room.render("Cancel", True, TEXT_WHITE)
    ok_label = font_room.render("Confirm", True, TEXT_WHITE)
    screen.blit(cancel_label, (cancel.centerx - cancel_label.get_width() // 2, cancel.centery - cancel_label.get_height() // 2))
    screen.blit(ok_label, (ok.centerx - ok_label.get_width() // 2, ok.centery - ok_label.get_height() // 2))


def handle_shutdown_confirm(px, py):
    if shutdown_ok_rect().inflate(8, 8).collidepoint(px, py):
        cancel_shutdown()
        shutdown_pi()
        return
    if shutdown_cancel_rect().inflate(8, 8).collidepoint(px, py):
        cancel_shutdown()


def shutdown_pi():
    """Turn the Pi off after Confirm, or after the heat shutdown.

    Paint the panel black first. The shutdown service paints it black
    again after the console stops, and leaves the display driver loaded.
    """
    global shutting_down, confirm_shutdown
    if shutting_down:
        return
    shutting_down = True
    confirm_shutdown = False
    screen.fill((0, 0, 0))
    present()
    print("Shutdown requested.", flush=True)
    result = subprocess.run(["sudo", "-n", "systemctl", "poweroff"], check=False)
    if result.returncode != 0:
        shutting_down = False
        print("Shutdown did not start.", flush=True)


def note_hot_temperature(temp_c, now):
    """A clean shutdown if the Pi stays at 80 C for 10 minutes."""
    if temp_c is None or temp_c < FAN_HOT_C:
        state.hot_since = 0
        return
    if not state.hot_since:
        state.hot_since = now
        return
    if now - state.hot_since >= HOT_SHUTDOWN_S:
        print("Still 80 C after 10 minutes. Shutting down.", flush=True)
        shutdown_pi()


def handle_tap(px, py):
    global settings_open, settings_drag
    if SETTINGS_BTN.inflate(6, 6).collidepoint(px, py):
        settings_open = not settings_open
        settings_drag = None
        if settings_open:
            state.presets_open = False
            state.selected = None
            close_maker_panel()
        return
    if settings_open:
        handle_settings_tap(px, py)
        return
    if state.controls_edit:
        handle_controls_tap(px, py)
        return
    button = bottom_button(px, py)
    if button == "house":
        state.view = "home"
        state.selected = None
        state.presets_open = False
        close_maker_panel()
        return
    if button == "star":
        toggle_maker()
        return
    if button == "power":
        ask_shutdown()
        return
    if not state.selected and jarvis_hit(px, py):
        open_presets()
        return
    if handle_maker_tap(px, py, bool(settings.get("listening"))):
        return
    if state.presets_open:
        name = preset_at(px, py)
        if name:
            apply_preset(name)
            return
        if not PRESET_PANEL.collidepoint(px, py):
            state.presets_open = False
        return
    if state.selected:
        if CLOSE.inflate(16, 16).collidepoint(px, py):
            state.selected = None
            return
        layout = menu_layout(state.selected)
        power = layout["power"]
        slider = layout["slider"]
        if power and power.inflate(12, 16).collidepoint(px, py):
            on, bri, _color = state.light_state.get(state.selected, (False, 1, None))
            send_state(state.selected, {"on": not on}, not on, bri)
            return
        if slider and slider.inflate(8, 20).collidepoint(px, py):
            apply_slider(px, force=True)
            return
        wheel = layout["wheel"]
        if wheel and (px - wheel[0]) ** 2 + (py - wheel[1]) ** 2 <= wheel[2] ** 2:
            apply_wheel(px, py)
            return
        for cx, cy, hue, rgb in layout["colors"]:
            if (px - cx) ** 2 + (py - cy) ** 2 <= 16 ** 2:
                send_state(
                    state.selected,
                    {"on": True, "hue": hue, "sat": 254},
                    True,
                    state.menu_bri,
                    rgb,
                    set_color=True,
                )
                return
        if not MENU.collidepoint(px, py):
            state.selected = None
        return
    if state.view == "office":
        lid = nearest_lamp(px, py, OFFICE_DOTS)
        if lid:
            state.selected = lid
            state.menu_bri = max(1, state.light_state.get(lid, (False, 1, None))[1])
        return
    if state.view == "bedroom":
        lid = nearest_lamp(px, py, BEDROOM_DOTS)
        if lid:
            state.selected = lid
            state.menu_bri = max(1, state.light_state.get(lid, (False, 1, None))[1])
        return
    if state.view == "living":
        plug_center = living_outline_centers()[3]
        if (px - plug_center[0]) ** 2 + (py - plug_center[1]) ** 2 <= (MEROSS_RADIUS + 14) ** 2:
            from bridge import meross

            meross.toggle()
            return
        lid = nearest_lamp(px, py, LIVING_DOTS)
        if lid:
            state.selected = lid
            state.menu_bri = max(1, state.light_state.get(lid, (False, 1, None))[1])
        return
    lid = lamp_at(px, py)
    if lid == "meross":
        from bridge import meross

        meross.toggle()
        return
    if lid:
        state.selected = lid
        state.menu_bri = max(1, state.light_state.get(lid, (False, 1, None))[1])
        return
    office = rooms["Office"]["rect"]
    if pygame.Rect(office).collidepoint(px, py):
        state.view = "office"
        return
    bedroom = rooms["Bedroom"]["rect"]
    if pygame.Rect(bedroom).collidepoint(px, py):
        state.view = "bedroom"
        return
    living = rooms["Living"]["rect"]
    if pygame.Rect(living).collidepoint(px, py):
        state.view = "living"
        return


finger = {"x": 0, "y": 0, "down": False, "got_x": False, "got_y": False, "fired": False, "wake_only": False}
press_fx = None
last_activity = time.time()
screen_state = "on"  # "on", "dim", "off"
shutting_down = False
confirm_shutdown = False
HOT_SHUTDOWN_S = 10 * 60


def voice_activity():
    """A heard command keeps the running console awake so the reply is visible."""
    global last_activity, screen_state
    if not state.console_awake:
        return
    last_activity = time.time()
    screen_state = "on"


def touch_activity():
    """Record input. Return True if this event should only wake the screen."""
    global last_activity, screen_state
    if not state.console_awake:
        return True
    last_activity = time.time()
    if screen_state != "on":
        screen_state = "on"
        return True
    return False


def apply_wheel(px, py):
    """Turn a point on the dial into a Hue color and send it."""
    if not state.selected:
        return
    wheel = menu_layout(state.selected)["wheel"]
    if not wheel:
        return
    cx, cy, _radius = wheel
    dx = px - cx
    dy = py - cy
    if dx == 0 and dy == 0:
        return
    frac = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
    hue = int(frac * 65535)
    red, green, blue = colorsys.hsv_to_rgb(frac, 1, 1)
    rgb = (int(red * 255), int(green * 255), int(blue * 255))
    bri = max(1, state.menu_bri)
    state.light_state[state.selected] = (True, bri, rgb)
    queue_color(state.selected, hue, 254, bri, rgb)


def apply_slider(px, force=False):
    if not state.selected:
        return
    slider = menu_layout(state.selected)["slider"] or SLIDER
    ratio = (px - slider.x) / max(1, slider.w)
    state.menu_bri = max(1, min(254, int(ratio * 254)))
    prev = state.light_state.get(state.selected, (False, state.menu_bri, None))
    state.light_state[state.selected] = (True, state.menu_bri, prev[2])
    queue_brightness(state.selected, state.menu_bri)


def note_press(px, py):
    global press_fx
    press_fx = (px, py, time.time())


def draw_press():
    if not press_fx:
        return
    px, py, started = press_fx
    age = time.time() - started
    if age > 0.3:
        return
    radius = int(6 + age * 46)
    alpha = int(230 * (1 - age / 0.3))
    size = radius * 2 + 4
    blob = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(blob, (255, 255, 255, alpha), (radius + 2, radius + 2), radius, 2)
    screen.blit(blob, (px - radius - 2, py - radius - 2))


def watch_touch(touch):
    """Use the landing point. A resistive panel's lift-off position often jumps off the button."""
    global settings_drag
    event = struct.Struct("llHHi")
    while True:
        ready, _, _ = select.select([touch], [], [], 0)
        if not ready:
            return
        try:
            data = os.read(touch, event.size * 64)
        except BlockingIOError:
            return
        for offset in range(0, len(data) - event.size + 1, event.size):
            _sec, _usec, kind, code, value = event.unpack_from(data, offset)
            if kind == 3 and code == 0 and finger["down"] and value > 0:
                finger["x"] = value
                finger["got_x"] = True
            elif kind == 3 and code == 1 and finger["down"] and value > 0:
                finger["y"] = value
                finger["got_y"] = True
            elif kind == 1 and code == 330 and value == 1:
                finger["down"] = True
                finger["fired"] = False
                finger["wake_only"] = False
                finger["got_x"] = False
                finger["got_y"] = False
            elif kind == 1 and code == 330 and value == 0:
                finger["down"] = False
                settings_drag = None
            elif kind == 0 and finger["down"] and finger["got_x"] and finger["got_y"]:
                point = ui_point(finger["x"], finger["y"])
                if not finger["fired"]:
                    finger["fired"] = True
                    note_press(*point)
                    if confirm_shutdown:
                        handle_shutdown_confirm(*point)
                        continue
                    # The red power button asks first, even if the screen is
                    # dimmed, Settings is open, or controls are being edited.
                    if state.console_awake and bottom_button(*point) == "power":
                        ask_shutdown()
                        continue
                    if not state.console_awake:
                        finger["wake_only"] = True
                        if standby_jarvis_hit(*point):
                            enter_console()
                        elif bottom_button(*point) == "power":
                            ask_shutdown()
                        continue
                    if touch_activity():
                        finger["wake_only"] = True
                        continue
                    handle_tap(*point)
                elif finger["wake_only"]:
                    continue
                elif settings_open and settings_drag:
                    apply_settings_slider(settings_drag, point[0])
                elif state.selected and not settings_open:
                    layout = menu_layout(state.selected)
                    slider = layout["slider"]
                    wheel = layout["wheel"]
                    if slider and slider.collidepoint(point):
                        apply_slider(point[0])
                    elif wheel and (point[0] - wheel[0]) ** 2 + (point[1] - wheel[1]) ** 2 <= wheel[2] ** 2:
                        apply_wheel(*point)


def hue_color_lamp_2_percent():
    """Starting dial position: Hue color lamp 2, or off if that lamp is off."""
    try:
        from bridge.hue import get_light

        bulb = get_light("17").get("state", {})
        if not bulb.get("on"):
            return 0
        bri = int(bulb.get("bri") or 0)
        return max(0, min(100, int(round(bri / 254 * 100))))
    except Exception as exc:
        print(f"Hue color lamp 2 not read: {exc}")
        return 0


def main():
    global screen_state
    # systemd stops the boot service with SIGTERM. Leave the loop so the fan is released.
    def _stop(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _stop)
    hide_cursor()
    load_settings()
    load_logo()
    touch_path = find_touch()
    touch = os.open(touch_path, os.O_RDONLY | os.O_NONBLOCK) if touch_path else None
    if touch is None:
        print("Touchscreen not found. Display only.")

    print("Console 1 on Waveshare. Tap Jarvis or say a start phrase. Ctrl+C to stop.")
    print("Sliders, the dial, and the button follow the controls saved in Settings.")
    wake = settings.get("wake_word") or "Jarvis"
    print(f"Say {wake}, then a light command. Settings can turn that off.")
    print("Console 1 is waiting on the start screen.")
    print("Button 1 is GPIO 21 (pin 40). Button 2 is GPIO 16 (pin 36).")
    print("Fan is the Pi 5 PWM header (FAN_PWM). Speed follows CPU temperature.")
    threading.Thread(target=brightness_sender, daemon=True).start()
    from voice.listen import start_listener

    start_listener(
        lambda: (not state.console_awake)
        or bool(settings.get("listening"))
        or state.voice_mode in ("wake_word", "preset_name"),
        voice_activity,
    )
    try:
        from bridge import meross

        meross.start()
        print("Meross plug control enabled.")
    except Exception as exc:
        print(f"Meross not started: {exc}")

    # A0–A3. Which lights each slider dims is stored in settings["controls"].
    # Slider 1 (A0) is disconnected: its reading does not stay stable.
    slider_channels = (("A1", 1), ("A2", 2), ("A3", 3))
    sliders = []
    try:
        import board
        import adafruit_bitbangio as bitbangio
        import adafruit_ads1x15.ads1115 as ADS
        from adafruit_ads1x15.analog_in import AnalogIn

        i2c = bitbangio.I2C(board.D6, board.D5)
        ads = ADS.ADS1115(i2c, address=0x48)
        sliders = [(name, AnalogIn(ads, channel)) for name, channel in slider_channels]
    except Exception as exc:
        print(f"Sliders not found: {exc}")

    encoder = None
    dial_pct = hue_color_lamp_2_percent()
    dial_shown = dial_pct
    last_turn = 0.0
    try:
        encoder = RotaryEncoder(12, 13, max_steps=0)
        encoder.steps = 0

        def on_rotate():
            nonlocal dial_pct, dial_shown, last_turn
            turned = encoder.steps
            encoder.steps = 0
            if not state.console_awake or touch_activity():
                # Startup, sleep, or the first action after dim only wakes.
                return
            if note_control_move("dial"):
                return
            if turned == 0:
                return
            now_turn = time.time()
            # One detent moves 2%. A burst closer than this is a fast spin.
            fast = (now_turn - last_turn) < 0.09
            last_turn = now_turn
            nxt = max(0, min(100, dial_pct + turned * 2))
            if nxt == dial_pct:
                return
            dial_pct = nxt
            if not fast:
                dial_shown = dial_pct
                set_brightness_from_steps(dial_pct, assigned_lights("dial"))

        encoder.when_rotated = on_rotate
    except Exception as exc:
        print(f"Dial not found: {exc}")
        encoder = None

    def run_button(name):
        print(f"{CONTROL_LABELS[name]} pressed.", flush=True)
        if not state.console_awake or touch_activity():
            # Startup and sleep wait for Jarvis or a start phrase.
            return
        if note_control_move(name):
            return
        preset = (settings.get("button_presets") or {}).get(name) or ""
        if preset:
            if not state.scenes:
                refresh_presets()
            print(f"{CONTROL_LABELS[name]} recalls {preset}.", flush=True)
            apply_preset(preset)
            return
        try:
            from bridge import meross

            lids = assigned_lights(name)
            if not lids:
                return
            if "meross" in lids and len(lids) == 1:
                meross.toggle()
                return
            turn_on = False
            for lid in lids:
                if lid == "meross":
                    if not state.meross_on:
                        turn_on = True
                elif not state.light_state.get(lid, (False, 0, None))[0]:
                    turn_on = True
            for lid in lids:
                if lid == "meross":
                    meross.set_on(turn_on)
                else:
                    on, bri, color = state.light_state.get(lid, (False, 1, None))
                    send_state(lid, {"on": turn_on}, turn_on, bri if turn_on else bri)
        except Exception as exc:
            print(f"Button: {exc}")

    # Button 1: BCM 21, header pin 40. Button 2: BCM 16, header pin 36.
    # GPIO 20 (pin 38) is the INMP441 microphone data line.
    held_buttons = []
    for name, gpio, pin in (("button", 21, 40), ("button2", 16, 36)):
        try:
            btn = Button(gpio, pull_up=True, bounce_time=0.05)
            btn.when_pressed = lambda n=name: run_button(n)
            held_buttons.append(btn)
            level = "pressed" if btn.is_pressed else "idle"
            print(f"{CONTROL_LABELS[name]} on GPIO {gpio} (pin {pin}): {level}.")
        except Exception as exc:
            print(f"{CONTROL_LABELS[name]} not found: {exc}")

    try:
        last_poll = 0.0
        last_slider = 0.0
        last_fan = 0.0
        slider_i = 0
        last_slider_pct = {}
        while True:
            if touch is not None:
                select.select([touch], [], [], 0.03)
                watch_touch(touch)
            else:
                time.sleep(0.03)
            now = time.time()
            if shutting_down:
                time.sleep(0.05)
                continue
            if sliders and now - last_slider >= 0.04:
                last_slider = now
                name, chan = sliders[slider_i]
                slider_i = (slider_i + 1) % len(sliders)
                lids = assigned_lights(name)
                if not (finger["down"] and state.selected in lids):
                    try:
                        volts = chan.voltage
                    except Exception:
                        volts = None
                    if volts is not None:
                        pct = max(0, min(100, int(round(volts / 3.3 * 100))))
                        prev = last_slider_pct.get(name)
                        # Slider noise sits around ±1%. Wait for a real move.
                        if prev is None:
                            last_slider_pct[name] = pct
                            if state.console_awake and not state.controls_edit and lids:
                                note_hardware_slider(lids, volts)
                        elif abs(pct - prev) >= 3:
                            last_slider_pct[name] = pct
                            if not state.console_awake:
                                continue
                            if note_control_move(name):
                                continue
                            if lids:
                                note_hardware_slider(lids, volts)
            if encoder is not None and dial_shown != dial_pct and (now - last_turn) >= 0.09:
                # The fast spin has settled. Jump to where the dial stopped.
                dial_shown = dial_pct
                if state.console_awake and not state.controls_edit:
                    set_brightness_from_steps(dial_shown, assigned_lights("dial"))
            elif encoder is not None and dial_shown != dial_pct and abs(dial_pct - dial_shown) >= 6:
                # Still spinning, and the picture is behind. Skip the steps.
                dial_shown = dial_pct
                if state.console_awake and not state.controls_edit:
                    set_brightness_from_steps(dial_shown, assigned_lights("dial"))
            if state.start_request:
                enter_console()
            poll_spoken_name()
            poll_spoken_wake()
            temp_c = pi_temperature()
            note_hot_temperature(temp_c, now)
            quiet = time.time() < state.speech_until
            if quiet or now - last_fan >= 0.2:
                apply_fan(temp_c, quiet=quiet)
                last_fan = now
            if now - last_poll >= 0.5 and not finger["down"] and (encoder is None or (now - last_turn) > 0.4):
                refresh_connection()
                refresh_presets()
                try:
                    from bridge import meross

                    meross.refresh()
                except Exception:
                    pass
                last_poll = now
            idle = now - last_activity
            if state.console_awake and idle > off_after():
                enter_sleep()
            elif state.console_awake and idle > dim_after():
                screen_state = "dim"
            elif state.console_awake:
                screen_state = "on"
            draw()
    except KeyboardInterrupt:
        pass
    finally:
        try:
            release_fan()
        except Exception:
            pass
        os.close(fb)
        if touch is not None:
            os.close(touch)
        pygame.quit()



if __name__ == "__main__":
    main()