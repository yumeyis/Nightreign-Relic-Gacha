# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 yumeyis

# The assertions in this suite match the Traditional Chinese texts; tests of other languages switch explicitly.
import os

from nrrelic import i18n

os.environ["LC_ALL"] = "zh_TW.UTF-8"       # RelicService() without a saved language then also picks Chinese

i18n.set_language("zh_tw")
