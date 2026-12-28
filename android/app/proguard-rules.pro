# 保留 Chaquopy 与 Python 桥接相关类，避免后续开启混淆时破坏反射调用
-keep class com.chaquo.python.** { *; }
-keep class com.bigbug4.iching.bridge.** { *; }
