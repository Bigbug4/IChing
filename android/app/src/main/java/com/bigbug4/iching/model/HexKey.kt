package com.bigbug4.iching.model

/**
 * 把六位二进制 key（上爻→初爻，阳=1、阴=0）转换为六爻图取值（初爻→上爻，阳 7 阴 8）。
 * 学习模块只读展示静态卦象，不含动爻。
 */
fun keyToLineValues(key: String): List<Int> =
    if (key.length == 6) key.reversed().map { if (it == '1') 7 else 8 } else emptyList()
