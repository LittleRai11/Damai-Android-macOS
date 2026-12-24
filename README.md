# Damai-Android-macOS

为了帮爸爸抢刘德华演唱会门票而折腾出来的项目。我想给爸爸买一张刘德华上海站的演唱会门票，但是黄牛居然要加价 1800 元。于是我决定自己想想办法…… 

- 我用的是Mac，找到的项目却主要面向Windows。
- 我用的是iPhone，找到的项目却需要安卓真机。
- 好不容易翻出来一台闲置的iQOO Z5，结果充了大半天都似乎抢救不回来。
- 又花了很久才把手机救活，里面居然还有很久前装的Magisk和Shizuku什么的。
- 好不容易连上了ADB，结果录入观演人信息的时候键盘死活不弹出来。研究了半天，发现是我自己把输入法卸载了……

## 所以我到底做了什么！

还是有一些值得叉腰的成果的！

基于原项目 `damai-android-rush-demo`，完成了以下修改：

- **macOS 适配**：让原本主要面向 Windows 的项目在我的 M2 MacBook Air 上成功运行。
- **Android 界面适配**：针对 iQOO Z5 的实际页面布局，补充了动态控件识别和页面检测。
- **页面状态识别**：完善了异常页面、验证码、待支付订单等状态的判断。
- **订单安全检查**：增加观演人数量、票数及票价核对，避免在信息不明确时继续提交。
- **异常处理**：补充 USB 断连、网络异常、订单状态未知等情况的处理。
- **Bug 修复**：发现并修复了稳定窗口计时被循环反复重置的问题。
- **测试与文档**：补充离线测试、技术说明、故障排查及使用文档。

最终的离线测试结果：

```text
47 passed
```

47 个！！！虽然测试通过不代表一定能买到票，但不妨碍我先高兴一下。

## 🛠️ 我的开发装备

| 设备 | 说明 |
| --- | --- |
| MacBook Air M2 | 主力开发设备 |
| iQOO Z5 | 从闲置状态紧急复活的功臣 |
| Android 13 | 测试环境 |
| Python 3.12 | 终于成功跑起来了 |
| GPT & DeepSeek | 两位互相审查代码的 AI 老师 |

## ⚠️ 目前的状态

macOS 环境已经跑通，安卓真机连接及部分页面识别已经验证，47 项离线测试通过。

但真实开售环境中的完整流程仍未验证，也不保证购票成功。项目不处理支付或验证码，请遵守平台购票规则。

本人也还在学习 Git、Python 和软件开发，有什么写得不好的地方欢迎指出！

## 💌 Acknowledgements

本项目基于 [jdong6389-crypto/damai-android-rush-demo](https://github.com/jdong6389-crypto/damai-android-rush-demo)，遵循 [Apache 2.0 License](LICENSE)，原项目版权及致谢见 [NOTICE](NOTICE)。

也感谢陪我折腾到凌晨的GPT和DeepSeek！

**Made with love, curiosity, and a very old Android phone.**

— LittleRai11 ♡

