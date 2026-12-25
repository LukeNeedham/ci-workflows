package com.lukeneedham.common.wishlist

/**
 * What every app that writes or reads a wishlist item agrees on (`docs/wishlist.md` of ci-workflows): the directory, the
 * name and the text of the file of an item, and the prompt that starts Claude on it. AppHub and the apps share it so they cannot drift apart.
 */
public object WishlistText {
    /** The directory of an app's repo that holds its wishlist: one Markdown file per wanted feature or change. */
    public const val directory: String = "wishlist"

    private const val maxSlugLength = 60

    /** The file name of an item called [title]: lower case words joined by hyphens, `Dark mode!` is `dark-mode.md`. Null when nothing is left of it. */
    public fun fileName(title: String): String? {
        val slug = title.lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-').take(maxSlugLength).trim('-')
        return if (slug.isEmpty()) null else "$slug.md"
    }

    /** The text of the file of an item: its title as the heading, then what is wanted. */
    public fun fileText(title: String, text: String): String {
        val body = text.trim()
        return "# ${title.trim()}\n" + if (body.isEmpty()) "" else "\n$body\n"
    }

    /** The prompt that starts a Claude session on the item [fileName] of [repo] (`owner/name`). It also tells Claude to remove the item when the work is done. */
    public fun prompt(repo: String, fileName: String): String =
        "Pick up the wishlist item named $fileName in the repo $repo: read $directory/$fileName, then implement it. " +
            "When the work is implemented, remove $directory/$fileName from the repo in the same pull request, " +
            "so the PR that implements the item also removes it from the wishlist."

    /** The link that opens Claude Code on the web on [repo] with [prompt] filled in. */
    public fun claudeUrl(repo: String, prompt: String): String =
        "https://claude.ai/code?repo=${PercentEncoding.encode(repo)}&prompt=${PercentEncoding.encode(prompt)}"
}
