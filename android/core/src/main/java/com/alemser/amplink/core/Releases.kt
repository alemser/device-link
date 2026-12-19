package com.alemser.amplink.core

import kotlinx.serialization.Serializable
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException

/**
 * The GitHub releases of a repository, as the app reads them: its own (`app-<n>`, [AppUpdate]) and the devices'
 * firmware (`<device>-<version>`, [Updater]) share alemser/device-link's list.
 */
@Serializable
internal data class GithubRelease(
    val tagName: String = "",
    val draft: Boolean = false,
    /** "2026-12-16T22:41:23Z": in this form, text order is time order. */
    val publishedAt: String? = null,
    val body: String? = null,
    val assets: List<GithubAsset> = emptyList(),
)

@Serializable
internal data class GithubAsset(val name: String, val browserDownloadUrl: String)

/**
 * The releases of [repo] that [match], the last published first; empty when none does. GitHub promises no order: on
 * 2026-12-19 it listed them by tag, backwards, and taking the first one put older firmware on two bridges. So the
 * whole list is read (GitHub can't filter by tag either) and ordered here by its dates.
 */
internal suspend fun OkHttpClient.newestReleases(
    api: String,
    repo: String,
    match: (GithubRelease) -> Boolean,
): List<GithubRelease> {
    val found = mutableListOf<GithubRelease>()
    for (page in 1..RELEASE_PAGES) {
        val body = fetch(Request.Builder().url("$api/repos/$repo/releases?per_page=$RELEASE_PAGE&page=$page").build())
        val releases = decode<List<GithubRelease>>(body)
        found += releases.filter { !it.draft && match(it) }
        if (releases.size < RELEASE_PAGE) break
    }
    return found.sortedByDescending { it.publishedAt.orEmpty() }
}

/** Whether [repo] has a release tagged [tag]: one request, `404` meaning no. Any other failure is an [IOException]. */
internal suspend fun OkHttpClient.releaseExists(api: String, repo: String, tag: String): Boolean {
    val a = answer(Request.Builder().url("$api/repos/$repo/releases/tags/$tag").build())
    return when {
        a.ok -> true
        a.code == 404 -> false
        else -> throw IOException("GitHub answered ${a.code} for the release $tag")
    }
}

/**
 * GitHub's largest page: the whole list in one request (65 releases, 100 KB compressed, on 2026-12-19), since it
 * allows 60 unauthenticated requests an hour.
 */
internal const val RELEASE_PAGE = 100
private const val RELEASE_PAGES = 20
