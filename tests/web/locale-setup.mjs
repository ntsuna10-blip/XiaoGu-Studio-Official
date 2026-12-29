// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
// XiaoGu Studio: the product opens in English, while the inherited assertions
// are written against the Chinese catalogue. Tests that check the default
// import DEFAULT_LOCALE instead of relying on this.
import { setActiveLocale } from "../../apps/web/src/i18n/messages.ts";
setActiveLocale("zh-CN");
