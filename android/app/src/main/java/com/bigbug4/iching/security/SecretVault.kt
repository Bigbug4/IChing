package com.bigbug4.iching.security

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * 在线增强 API 密钥保管：Android Keystore（AES/GCM）加密后仅存密文。
 * 配置只保存 key_ref（[KEY_REF]），SharedPreferences 中不出现明文；密钥只在发起请求时读入内存。
 */
object SecretVault {

    const val KEY_REF = "iching_online_api_key"
    private const val ALIAS = "iching_online_key"
    private const val PREFS = "iching_secret"
    private const val ANDROID_KEYSTORE = "AndroidKeyStore"

    private fun prefs(context: Context) =
        context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    private fun getOrCreateKey(): SecretKey {
        val store = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
        (store.getEntry(ALIAS, null) as? KeyStore.SecretKeyEntry)?.let { return it.secretKey }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE)
        generator.init(
            KeyGenParameterSpec.Builder(
                ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build(),
        )
        return generator.generateKey()
    }

    fun hasKey(context: Context): Boolean = prefs(context).contains(KEY_REF)

    fun save(context: Context, secret: String): Boolean {
        val trimmed = secret.trim()
        if (trimmed.isEmpty()) return false
        return try {
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
            val iv = Base64.encodeToString(cipher.iv, Base64.NO_WRAP)
            val body = Base64.encodeToString(cipher.doFinal(trimmed.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
            prefs(context).edit().putString(KEY_REF, "$iv:$body").apply()
            true
        } catch (exc: Exception) {
            false
        }
    }

    fun load(context: Context): String? {
        val stored = prefs(context).getString(KEY_REF, null) ?: return null
        return try {
            val parts = stored.split(":")
            if (parts.size != 2) return null
            val cipher = Cipher.getInstance("AES/GCM/NoPadding")
            cipher.init(
                Cipher.DECRYPT_MODE,
                getOrCreateKey(),
                GCMParameterSpec(128, Base64.decode(parts[0], Base64.NO_WRAP)),
            )
            String(cipher.doFinal(Base64.decode(parts[1], Base64.NO_WRAP)), Charsets.UTF_8)
        } catch (exc: Exception) {
            null
        }
    }

    fun clear(context: Context) {
        prefs(context).edit().remove(KEY_REF).apply()
    }
}
