package com.lukeneedham.common.webview

import android.webkit.WebResourceResponse
import java.io.ByteArrayInputStream

/**
 * Keeps ads out of a page shown in a `WebView`, like a browser's content blocker would: requests to known ad hosts
 * are answered with nothing ([isAdHost], [emptyResponse]), and the banner containers that still end up in the page are
 * hidden by a script ([hideAdsScript]). [AdBlockingWebViewClient] wires both into a `WebView`, so an app rarely calls this directly.
 *
 * This is the setup of every WebView wrapper app (docs/webview-app.md in ci-workflows). What is specific to one site (its own ad
 * slots, a layout that reserves room for them) is not here: it is the `siteCss` the app passes.
 */
public object AdBlocker {

    /** A request to one of these hosts, or any subdomain of them, is blocked. */
    private val AD_HOSTS = listOf(
        // Google
        "doubleclick.net",
        "googlesyndication.com",
        "googleadservices.com",
        "googletagservices.com",
        "adservice.google.com",
        // Other large ad networks and exchanges
        "adnxs.com",
        "amazon-adsystem.com",
        "criteo.com",
        "criteo.net",
        "taboola.com",
        "outbrain.com",
        "rubiconproject.com",
        "pubmatic.com",
        "openx.net",
        "adsrvr.org",
        "casalemedia.com",
        "33across.com",
        "smartadserver.com",
        "adform.net",
        "moatads.com",
        "advertising.com",
        "media.net",
        "yieldmo.com",
        "sharethrough.com",
        "indexww.com",
        "lijit.com",
        "sovrn.com",
        "teads.tv",
        "adcolony.com",
        "applovin.com",
        "unityads.unity3d.com",
        "a-ads.com",
        "ezoic.net",
        "mediavine.com",
        "adsterra.com",
        "exoclick.com",
        "propellerads.com",
        "monetag.com",
        // Web game ad providers
        "gamedistribution.com",
        "adinplay.com",
        "venatus.com",
        "playwire.com",
        "cpmstar.com",
        "adsafeprotected.com",
    )

    /** Whether [host] is an ad host, or a subdomain of one. */
    public fun isAdHost(host: String): Boolean {
        val h = host.lowercase()
        return AD_HOSTS.any { h == it || h.endsWith(".$it") }
    }

    /** The answer to a blocked request: an empty text file, so nothing is downloaded or shown. */
    public fun emptyResponse(): WebResourceResponse = WebResourceResponse("text/plain", "utf-8", ByteArrayInputStream(ByteArray(0)))

    /**
     * The JavaScript that hides the usual ad containers with a stylesheet, and any empty bar left pinned to the bottom of the screen
     * where a blocked ad slot was. Safe to run more than once per page. [siteCss] is added to the stylesheet: the rules of one site (the
     * selectors of its own ad slots, a layout fix), written as plain CSS.
     */
    public fun hideAdsScript(siteCss: String = ""): String = HIDE_ADS_SCRIPT.replace("__SITE_CSS__", jsString(siteCss))

    /** [text] as the body of a single quoted JavaScript string. */
    private fun jsString(text: String): String =
        text.replace("\\", "\\\\").replace("'", "\\'").replace("\r", "").replace("\n", "\\n")

    private const val HIDE_ADS_SCRIPT = """
        (function () {
          if (document.getElementById('common-hide-ads')) return;
          var style = document.createElement('style');
          style.id = 'common-hide-ads';
          style.textContent = [
            '.mv_slot_target',
            '[id^="mv-"]',
            '[class*="mv-sticky"]',
            'ins.adsbygoogle',
            '[class*="adsbygoogle"]',
            '[id^="google_ads"]',
            '[id^="div-gpt-ad"]',
            '[id^="aswift"]',
            'iframe[src*="doubleclick.net"]',
            'iframe[src*="googlesyndication.com"]',
            'iframe[src*="amazon-adsystem.com"]',
            'iframe[src*="adnxs.com"]',
            '[id*="banner-ad" i]',
            '[class*="banner-ad" i]',
            '[id*="bannerad" i]',
            '[class*="bannerad" i]',
            '[id*="ad-banner" i]',
            '[class*="ad-banner" i]',
            '[id*="adbanner" i]',
            '[class*="adbanner" i]',
            '[id*="ad-container" i]',
            '[class*="ad-container" i]',
            '[id*="adcontainer" i]',
            '[class*="adcontainer" i]'
          ].join(',') + '{display:none !important;height:0 !important;min-height:0 !important;}' + '__SITE_CSS__';
          (document.head || document.documentElement).appendChild(style);

          // With the ad requests blocked, a site's ad slot is left behind as an empty bar pinned to the bottom of the
          // screen that still covers the content. Hide any such empty bar entirely.
          function hideEmptyBottomBars() {
            var vw = window.innerWidth, vh = window.innerHeight;
            var all = document.body ? document.body.getElementsByTagName('*') : [];
            for (var i = 0; i < all.length; i++) {
              var el = all[i];
              if (el.dataset && el.dataset.adBlockerHidden) continue;
              var cs = getComputedStyle(el);
              if (cs.position !== 'fixed' && cs.position !== 'sticky') continue;
              var r = el.getBoundingClientRect();
              if (r.height <= 0 || r.height > vh * 0.3 || r.width < vw * 0.8) continue;
              if (Math.abs(r.bottom - vh) > 4) continue;
              if ((el.innerText || '').trim() !== '') continue;
              if (el.querySelector('img,canvas,video,svg,button,input,a,[role="button"]')) continue;
              el.style.setProperty('display', 'none', 'important');
              el.dataset.adBlockerHidden = '1';
            }
          }
          var scheduled = false;
          function schedule() {
            if (scheduled) return;
            scheduled = true;
            setTimeout(function () { scheduled = false; hideEmptyBottomBars(); }, 300);
          }
          hideEmptyBottomBars();
          new MutationObserver(schedule).observe(document.documentElement, {
            childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class']
          });
          window.addEventListener('resize', schedule);
          setInterval(hideEmptyBottomBars, 2000);
        })();
    """
}
