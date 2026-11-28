# 3DMine 2017.5 命令可达性台账

四套中文 CUI 共 753 条活动命令、35 个命名空间、27 条纯注释命令和 37 组别名绑定。
独立 Python 2.7.18 进程读到 98 个类和 59 个枚举，其中 96 个类列入静态目录。
完整标签和相对来源文件记录在 [JSON 台账](../data/reachability-ledger.json)。

| 状态 | 证据范围 |
| --- | --- |
| `VERIFIED_LIVE` | 实机命令输出或 Python 类型的运行时发现。调用证据另见原生操作与对账。 |
| `STATICALLY_MAPPED` | CUI、命令桥接入口、同类 L0 运算或 XML 注释的静态证据。 |
| `REQUIRES_HUMAN_OR_LICENSE` | 需要核对业务输入、许可或交互前置条件。 |
| `INTERACTIVE_ONLY` | 实机达到需要人确认参数的窗口。 |
| `POLICY_RESTRICTED_DISCOVERY_ONLY` | 供检索和审计。原生命令桥拒绝执行。 |

命令路由统计 · COMMENT_ONLY 27 · DISCOVERY_ONLY 37 · INTERACTIVE_OR_HUMAN 4 · L0 1 · L1 20 · L3 691

## 专题实机验收

| 专题 | 已验证的结果 | 命令状态 |
| --- | --- | --- |
| 露天境界 | 独立进程重开 6 个既有嵌套坑曲面，三角网摘要一致。L0 从面片复算面积、高程及局部倾角。 | `INTERACTIVE_ONLY`，返回 4，窗口「露天境界优化」，看到坡度、参数导入和运行控件。 |
| 地下开拓与排产 | 独立进程重开 265 个开拓实体，原生保存并重开 19 条排产分支，L0 长度合计 1,662.188 m。 | `INTERACTIVE_ONLY`，返回 4，窗口「排产参数」要求开始日期。 |
| 三维通风 | 清零派生输入的已存风量后实算，原生写出并重开 30 条分支，30 条风量恢复非零。22 个节点以 2 mm 容差归并，最大内部残差 0 m³/s、边界净流量 0 m³/s。 | `VERIFIED_LIVE`，返回 0。 |
| 中深孔专题围岩几何 | 独立重开巷道样本 3 个曲面及矿体样本 15 个曲面，三角网摘要一致。 | 几何读取已验证。 |
| 块体体积 | 全模型 533,000,000 m³，矿体约束内 9,124,500 m³。独立进程重开复报一致，L0 按单元尺寸及数量复算，两个相对残差分别为 0 和 0。 | `INTERACTIVE_ONLY`，菜单返回 4 并打开「块体模型报告」。体积由进程内 BlocksReport 输出。 |

冻结通风样本按原坐标精确连接时，两个相距 1 mm 的端点分开，最大内部残差为 7.786 m³/s。2 mm 是本次 L0 审计的连接容差。
境界样本记录的是既有曲面，排产样本记录的是原生保存后重开的既有分支。块体 L0 核验覆盖选后单元的体积合计。中深孔部分覆盖普通巷道和矿体网格读回。
部分地下和围岩网格在坐标量级约 10⁹ 时，厂商闭合体积与移到局部原点后的独立积分出现明显差异。最大相对差异分别为地下 8058.43%、围岩巷道 2.79%、围岩矿体 248.21%。这三份专题证据的验收范围为几何重开，块体报告是另一项体积对账。
原生输出与 UIA 回执位于 `.wave2/acceptance/95cb1790`。原始样本和原生副本均位于 Git 忽略区。

## Wave 4 原生操作与对账

37 条活动命令保留发现与审计身份。Python 调度器与原生桥分别校验执行策略。

L2 的类型化向量、三维折线、三角形和长方体过程在独立 Py2.7 中执行并读回。活动文档过程通过进程内 Python 读回实体及模型连接状态。L3 在私有桌面实测一次性修订号、模态拒绝、日期写入、按钮点击及主动回读。

活动文档读回 62,652 个实体、2 个图纸布局，块体已连接并返回 3 个字段。

储量 ABI 在独立进程中复报一致。总体积 10,680,500 m³，矿石 25,092,375 t，TFe 52.062978%，金属 13,063,837.603 t。L0 体积、矿石量和金属量相对残差均为 0。

排产确认开始日期 2010-02-01。原生采掘计划命令完成，重开 19 条分支，L0 长度 1,662.188 m。

两份原生报表分别读回 2010-01-01 和 2010-02-01，工期均为 1,105 天，总掘进体积 8,951.15 m³。按均一断面分支分摊，首月进尺分别为 27 m 与 24 m。

清零的 30 条通风分支重新求解并在独立进程读回，边界净流量 0 m³/s。

几何重开核对 3 个巷道曲面、15 个矿体曲面及 327 条既有折线。

影分身导入路径重写后的参数，原生求解产生 .wave4/topics/7519cf8f/7519cf8f-pit-report.txt。优化模型验收状态为 MODEL_REOPENED_AND_RECONCILED。

新建 `.wave4/topics/7519cf8f/7519cf8f-pit-shells.3dm` 独立重开后，10 个曲面指纹一致。最优曲面坑底 60 m，最大面片倾角 82.35°，表面积 520,697.63 m²。L0 地表净挖方与原生报告的相对差为 0.4465%。

## 人工签发草稿门控（爆破 CAD）

37 条爆破设计命令保持默认 `POLICY_RESTRICTED_DISCOVERY_ONLY` 拦截；仅在显式声明 `native.blasting_cad@1` 能力并传入 `draft_for_human_signoff=True` 时才可在私有桌面派发生成 CAD 草稿。每条授权回执强制携带 `DRAFT_PENDING_LICENSED_ENGINEER_SIGN_OFF` 签发印章（GB 6722 / 注册爆破工程师审阅要求），`auto_field_execution_authorized` 恒为 `false`，AI 职责限定为 CAD 草绘与参数计算，禁止自动下发至现场。

| 命令 | 默认拦截 | 签发草稿门控 |
| --- | --- | --- |
| `AppServerM10Ext::CancelDesignMode` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::ChargeHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CopyRingHoles` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CreateBlastLayout` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CreateHoleBoundary` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CreateParallelHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CreateRingBlastCell` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CreateRingHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CreateRingHole2` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CreateSingleHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::CutBlastCellSolid` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::DefineRigPosition` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::DesignMode` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::DisplayRingHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::ModifyHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::PlotBlastCell` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::ReportGrade` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::ReportHoleToExcel` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM10Ext::Setup` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastAnimation` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastCharge` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastChargeSetup` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastContoure` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastCopyCharge` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastFireSource` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastHoleRenumber` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastHoleSetup` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastImportHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastMoveDirect` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastReport` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastTie` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::BlastTimeEnvelope` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::CreateHoleAlongString` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::CreateManyHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::CreateSingleHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::DeleteBlastHole` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |
| `AppServerM18::DisplayBlastInfo` | `POLICY_RESTRICTED_DISCOVERY_ONLY` | SIGNOFF_DRAFT_GATED |

## 命令

| 命令 | 路由 | 状态 |
| --- | --- | --- |
| `AppModuleMapgis::ConfigMapLib` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::CreateCustomHatch` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::CreateCustomSubGraph` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::GetHatchBoudary` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::GetMapgisZoneBoudary` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppModuleMapgis::InsertMapgisHatch` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::InsertSubGraph` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::SaveMapGisMPJFile` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::SaveMapGisWLFile` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::SaveMapGisWPFile` | L3 | STATICALLY_MAPPED |
| `AppModuleMapgis::SaveMapGisWTFile` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::CombinGeoSection` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::CreateExtroSection` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::CreateGeoList` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::CreateGradeSection` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::CreateLPSection` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::ExtractSectionInfo` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::ReCombInvalidTriNoCenter` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::ReportSectionFun` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::SevenParam` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::getSolidVolumeByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::openPtArray` | L3 | STATICALLY_MAPPED |
| `AppServer32_Lu::saveFileBySublayer` | L3 | STATICALLY_MAPPED |
| `AppServerEditMenu::CustomiseProfile` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AcqireThreePointCircle` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AcquireLayerExtend` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AcquireTransformCood` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Acquire_3DCoord` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Acquire_3PointAngle` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Acquire_Area` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Acquire_DistAngle` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Acquire_Point` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Acquire_SegmentCoord` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ActiveLayer` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AddSelected` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AppAbout` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AppHelp` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AppLoad` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AppendObjectToLayout` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AquireTwoLineAngle` | L3 | STATICALLY_MAPPED |
| `AppServerM0::AquireVolume` | L0 | STATICALLY_MAPPED |
| `AppServerM0::BrowseMultiLanguage` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ButtonSphereOrbit` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ButtonZOrbit` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Camera2D` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Camera3D` | L3 | STATICALLY_MAPPED |
| `AppServerM0::CameraPan` | L3 | STATICALLY_MAPPED |
| `AppServerM0::CameraTarget` | L3 | STATICALLY_MAPPED |
| `AppServerM0::CameraZoom` | L3 | STATICALLY_MAPPED |
| `AppServerM0::CameraZoomBox` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ChangeMatrixModelling` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ChangeSliceDir` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ClearTempMarker` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Clear_Viewport` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ConstantSpin` | L3 | STATICALLY_MAPPED |
| `AppServerM0::CreateDynamicCuttingPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM0::CreateKantanObject` | L3 | STATICALLY_MAPPED |
| `AppServerM0::CustomColorManage` | L3 | STATICALLY_MAPPED |
| `AppServerM0::DimStyle` | L3 | STATICALLY_MAPPED |
| `AppServerM0::DiplayHideXyzInd` | L3 | STATICALLY_MAPPED |
| `AppServerM0::DispalyDescText` | L3 | STATICALLY_MAPPED |
| `AppServerM0::DispalyPolyPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM0::DisplaySnapPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Display_2D_Grid` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Display_3D_Grid` | L3 | STATICALLY_MAPPED |
| `AppServerM0::DownloadMovie` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM0::DropImaging` | L3 | STATICALLY_MAPPED |
| `AppServerM0::EditSingleSelection` | L3 | STATICALLY_MAPPED |
| `AppServerM0::EditStringByGrid` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ExitApp` | L3 | STATICALLY_MAPPED |
| `AppServerM0::FileLicense` | L3 | STATICALLY_MAPPED |
| `AppServerM0::FileNew` | L3 | STATICALLY_MAPPED |
| `AppServerM0::FileOpenStaticsExe` | L3 | STATICALLY_MAPPED |
| `AppServerM0::HideDescText` | L3 | STATICALLY_MAPPED |
| `AppServerM0::HideObjects` | L3 | STATICALLY_MAPPED |
| `AppServerM0::HideObjectsSimilar` | L3 | STATICALLY_MAPPED |
| `AppServerM0::HidePolyPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ImageToFile` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertBasicStatics` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertChart` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertDTMTexture` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertHatch` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertLeaderDim` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertLegend` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertMText` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertOLEObject` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertPicture` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertPlotLayout` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertPlotViewport` | L3 | STATICALLY_MAPPED |
| `AppServerM0::InsertSText` | L3 | STATICALLY_MAPPED |
| `AppServerM0::IsolateObjects` | L3 | STATICALLY_MAPPED |
| `AppServerM0::IsolateObjectsSimilar` | L3 | STATICALLY_MAPPED |
| `AppServerM0::LayerManage` | L3 | STATICALLY_MAPPED |
| `AppServerM0::LineTypeManage` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ListObject` | L3 | STATICALLY_MAPPED |
| `AppServerM0::MatchProperty` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ModifyLayer` | L3 | STATICALLY_MAPPED |
| `AppServerM0::OnFileRedo` | L3 | STATICALLY_MAPPED |
| `AppServerM0::OnFileUndo` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Plane_XY` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Plane_XZ` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Plane_YX` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Plane_YZ` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Plane_ZX` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Plane_ZY` | L3 | STATICALLY_MAPPED |
| `AppServerM0::PlotSettings` | L3 | STATICALLY_MAPPED |
| `AppServerM0::PrintPdf` | L3 | STATICALLY_MAPPED |
| `AppServerM0::QuickSelect` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ReleaseNote3DMine` | L3 | STATICALLY_MAPPED |
| `AppServerM0::RendermodeEdgeOnOff` | L3 | STATICALLY_MAPPED |
| `AppServerM0::RendermodeFaceOnOff` | L3 | STATICALLY_MAPPED |
| `AppServerM0::RendermodeGouraudOnOff` | L3 | STATICALLY_MAPPED |
| `AppServerM0::Save3DMinePrintingFile` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SaveAsCADAndOpen` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SelectByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SelectByPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SelectSimilar` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SelectionAll` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SelectionAntiSelect` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SelectionProjectToPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SelectionUnSelect` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SetLangugeChinese` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SetLangugeEnglish` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SetLangugeFrench` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SetLangugeRussian` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SetLangugeSpanish` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SetLightBrightness` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ShowAcceTable` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ShowHideProperty` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ShowVentHelp` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ShowWindowDlg` | L3 | STATICALLY_MAPPED |
| `AppServerM0::SystemOption` | L3 | STATICALLY_MAPPED |
| `AppServerM0::UnIsolateObjects` | L3 | STATICALLY_MAPPED |
| `AppServerM0::VBAIDE` | L3 | STATICALLY_MAPPED |
| `AppServerM0::VBANewProject` | L3 | STATICALLY_MAPPED |
| `AppServerM0::VBAProjectLoad` | L3 | STATICALLY_MAPPED |
| `AppServerM0::VBARunMacro` | L3 | STATICALLY_MAPPED |
| `AppServerM0::VBASecurity` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ViewAnimate` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ViewFullScreen` | L3 | STATICALLY_MAPPED |
| `AppServerM0::WindowClose` | L3 | STATICALLY_MAPPED |
| `AppServerM0::WindowCloseAll` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ZommToExtend` | L3 | STATICALLY_MAPPED |
| `AppServerM0::ZoomBack` | L1 | STATICALLY_MAPPED |
| `AppServerM10::CreateSliceAlongString` | L3 | STATICALLY_MAPPED |
| `AppServerM10::CreateSlicePart` | L3 | STATICALLY_MAPPED |
| `AppServerM10Ext::CancelDesignMode` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::ChargeHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CopyRingHoles` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CreareArc3By3HPoint` | L1 | STATICALLY_MAPPED |
| `AppServerM10Ext::CreateBlastLayout` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CreateHoleBoundary` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CreateMinedStopeBoundary` | L1 | STATICALLY_MAPPED |
| `AppServerM10Ext::CreateParallelHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CreateRingBlastCell` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CreateRingHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CreateRingHole2` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CreateSingleHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::CreateStopeSolid` | L1 | STATICALLY_MAPPED |
| `AppServerM10Ext::CreateVerticalPointByHeight` | L1 | STATICALLY_MAPPED |
| `AppServerM10Ext::CutBlastCellSolid` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::DefineMineDate` | L1 | STATICALLY_MAPPED |
| `AppServerM10Ext::DefineRigPosition` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::DesignMode` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::DisplayRingHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::DrawVShap` | L1 | STATICALLY_MAPPED |
| `AppServerM10Ext::ModifyHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::PlaneReport` | L1 | STATICALLY_MAPPED |
| `AppServerM10Ext::PlotBlastCell` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::ReportGrade` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::ReportHoleToExcel` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM10Ext::SetStopeOffsetDist` | L1 | STATICALLY_MAPPED |
| `AppServerM10Ext::Setup` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM11::CopyEntityForPlot` | L3 | STATICALLY_MAPPED |
| `AppServerM11::CopyTextToClipbrd` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ImportMicroMineSolidFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ImportMicroMineStringFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ImportSouthCass` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ImportText` | L3 | STATICALLY_MAPPED |
| `AppServerM11::InitialSouthCass` | L3 | STATICALLY_MAPPED |
| `AppServerM11::OpenSurferASCFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::OpenTiffFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::PasteFromClipBrd` | L3 | STATICALLY_MAPPED |
| `AppServerM11::QuickSaveFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::Read3DMineFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ReadCadFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ReadDatamineFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ReadMapgisFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ReadMapgisTextFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ReadMapgisTinFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ReadShpFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ReadSurpacFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::ReleaseProjectFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::SaveFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::SaveSelection` | L3 | STATICALLY_MAPPED |
| `AppServerM11::SaveVRMLFile` | L3 | STATICALLY_MAPPED |
| `AppServerM11::SelectionCopyToClipbrd` | L3 | STATICALLY_MAPPED |
| `AppServerM14::LongScheduler` | L3 | STATICALLY_MAPPED |
| `AppServerM14::PitOptimise` | L1 | VERIFIED_LIVE |
| `AppServerM14::PitSchedulerByLine` | L3 | STATICALLY_MAPPED |
| `AppServerM14::PitSchedulerByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM14::PitSchedulerBySingleBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM15::AlignTextFormat` | L3 | STATICALLY_MAPPED |
| `AppServerM15::CenterLineUgBranchSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM15::CreateCone` | L3 | STATICALLY_MAPPED |
| `AppServerM15::CreateConeBase` | L3 | STATICALLY_MAPPED |
| `AppServerM15::CreateDummyHoleTable` | L3 | STATICALLY_MAPPED |
| `AppServerM15::CreateUgCrossTwoLineLabel` | L3 | STATICALLY_MAPPED |
| `AppServerM15::CreateUgGraphyLabel` | L3 | STATICALLY_MAPPED |
| `AppServerM15::PlotDrillHoleAltitude` | L3 | STATICALLY_MAPPED |
| `AppServerM15::PlotDrillHoleCollar` | L3 | STATICALLY_MAPPED |
| `AppServerM15::QueryNearestDis` | L3 | STATICALLY_MAPPED |
| `AppServerM15::RecreateTextDensity` | L3 | STATICALLY_MAPPED |
| `AppServerM15::TransformTextToOutline` | L3 | STATICALLY_MAPPED |
| `AppServerM16::AnimateBySolidID` | L3 | STATICALLY_MAPPED |
| `AppServerM16::BranchSchedularSetup` | INTERACTIVE_OR_HUMAN | REQUIRES_HUMAN_OR_LICENSE |
| `AppServerM16::DrawGantt` | L3 | STATICALLY_MAPPED |
| `AppServerM16::SchedularAnimate` | L3 | STATICALLY_MAPPED |
| `AppServerM16::SchedularSetup` | L1 | VERIFIED_LIVE |
| `AppServerM16::UgSchedularReport` | L1 | VERIFIED_LIVE |
| `AppServerM17::AppendObjectToDWG` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CancelAllCuttingPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM17::ClipViewportForPlot` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CloseSectionManage` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CreateCuttingPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CreateCuttingPlaneManage` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CreateSectionManage` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CreateSliceAlongStringByStep` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CreateSliceByPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CreateSliceSeriesVertical` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM17::CutPlaneForPlot` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CutPredefinedSection` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CutSectionByDragLine` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CutStringByCurPlane` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM17::CuttingPlaneBackward` | L3 | STATICALLY_MAPPED |
| `AppServerM17::CuttingPlaneForward` | L3 | STATICALLY_MAPPED |
| `AppServerM17::DefineCuttingPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM17::PreviewCurForwardAndBackCutPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM17::RotateViewToCuttingPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM18::BlastAnimation` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastCharge` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastChargeSetup` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastContoure` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastCopyCharge` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastFireSource` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastHoleRenumber` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastHoleSetup` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastImportHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastMoveDirect` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastReport` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastTie` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::BlastTimeEnvelope` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::CreateHoleAlongString` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::CreateManyHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::CreateSingleHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::DeleteBlastHole` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM18::DisplayBlastInfo` | DISCOVERY_ONLY | POLICY_RESTRICTED_DISCOVERY_ONLY |
| `AppServerM19::AssignAuGrade` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM19::AssignMinedBlock` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM19::AssignResClass` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM19::AssignTriMine` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM19::DisplayModel` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM19::RemoveByConstraint` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM19::Report` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM19::create` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM19::setup` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM1::AdvancedStringMath` | L3 | STATICALLY_MAPPED |
| `AppServerM1::AutoLinkLine` | L3 | STATICALLY_MAPPED |
| `AppServerM1::BreakInPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CenterLineOffset` | L3 | STATICALLY_MAPPED |
| `AppServerM1::ChangeStringDirection` | L3 | STATICALLY_MAPPED |
| `AppServerM1::ClipByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM1::ContinueDrawPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CoordLableByObject` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CoordLableTable` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CopyObject` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CopyObjectWithBasePoint` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreateAlignedDimension` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreateAngularDimension` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreateDiametricDimension` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreateLinearDimension` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreateOrdinateDimension` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreatePolygonExtendSlice` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreatePolygonExtendSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreatePrismSolids` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreateRadiusDimension` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CreateTriAngularDimension` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Arc` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Circle` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Circle2` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Circle3` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Circle4` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Island` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_MultiPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Point` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Polygon` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Polyline` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Rectangle` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_Scresh` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Create_line` | L3 | STATICALLY_MAPPED |
| `AppServerM1::CutObject` | L3 | STATICALLY_MAPPED |
| `AppServerM1::DrawCoordLable` | L3 | STATICALLY_MAPPED |
| `AppServerM1::DrawLineByGrad` | L3 | STATICALLY_MAPPED |
| `AppServerM1::DrawPolyArc` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditChangeZValue` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditExplode` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditLayerCleanCrossLine` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditLayerCleanDuplicatePoint` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditLayerCleanDuplicateSegment` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditPolygonCentroid` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditSmoothPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditSmoothZEuqalZero` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditZByPickPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditZByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM1::EditZBySerachNeastPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_AddPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_AddPointsInLines` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Break` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_BreakPartial` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Chamfer` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_ClosePolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Copy` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_CreatePointByBearingDist` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_CreatePointByCross` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_EditPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Extend` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Fillet` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_JionPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Mirro` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Move` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_OpenPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_PolygonAnalyse` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_PolygonBool` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_PolygonBoolOpManyUnoin` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Rotate` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Scale` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Edit_Trim` | L3 | STATICALLY_MAPPED |
| `AppServerM1::FillPolyonByTriangle` | L3 | STATICALLY_MAPPED |
| `AppServerM1::GPSDropSolidOverDtm` | L3 | STATICALLY_MAPPED |
| `AppServerM1::InsertExcelTable` | L3 | STATICALLY_MAPPED |
| `AppServerM1::InsertPlotCoord` | L3 | STATICALLY_MAPPED |
| `AppServerM1::KeepPointInisdeSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM1::KeepPointUpDownDtm` | L3 | STATICALLY_MAPPED |
| `AppServerM1::MapTransformMany` | L3 | STATICALLY_MAPPED |
| `AppServerM1::OrderLabel` | L3 | STATICALLY_MAPPED |
| `AppServerM1::PasteObject` | L3 | STATICALLY_MAPPED |
| `AppServerM1::PasteObjectOrignPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM1::PointByRelativeAngleDist` | L3 | STATICALLY_MAPPED |
| `AppServerM1::PolyArcByPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM1::PolyArcExplodeToLine` | L3 | STATICALLY_MAPPED |
| `AppServerM1::PolyArcLink` | L3 | STATICALLY_MAPPED |
| `AppServerM1::PolyArcSwapDir` | L3 | STATICALLY_MAPPED |
| `AppServerM1::RapidPolyArcLable` | L3 | STATICALLY_MAPPED |
| `AppServerM1::STextToMText` | L3 | STATICALLY_MAPPED |
| `AppServerM1::SelectionDelete` | L3 | STATICALLY_MAPPED |
| `AppServerM1::Transform2Point` | L3 | STATICALLY_MAPPED |
| `AppServerM1::TransformSwap` | L3 | STATICALLY_MAPPED |
| `AppServerM1::TrimByFixDist` | L3 | STATICALLY_MAPPED |
| `AppServerM21::TraditonResourceCaculate` | L3 | STATICALLY_MAPPED |
| `AppServerM21::TraditonResourceLable` | L3 | STATICALLY_MAPPED |
| `AppServerM21::TraditonResourceReport` | L3 | STATICALLY_MAPPED |
| `AppServerM23::AddCross` | L3 | STATICALLY_MAPPED |
| `AppServerM23::ArcLable` | L3 | STATICALLY_MAPPED |
| `AppServerM23::CreateCave` | L3 | STATICALLY_MAPPED |
| `AppServerM23::CreateGarage` | L3 | STATICALLY_MAPPED |
| `AppServerM23::CreateWallLine` | L3 | STATICALLY_MAPPED |
| `AppServerM23::CreateYard` | L3 | STATICALLY_MAPPED |
| `AppServerM23::DevAssignNewBranchZ` | L3 | STATICALLY_MAPPED |
| `AppServerM23::DevBreakLine` | L3 | STATICALLY_MAPPED |
| `AppServerM23::DevCalcShareLine` | L3 | STATICALLY_MAPPED |
| `AppServerM23::DevCheckGrad` | L3 | STATICALLY_MAPPED |
| `AppServerM23::DevCreateSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM23::DevDropLine` | L3 | STATICALLY_MAPPED |
| `AppServerM23::DevProfileInfo` | L3 | STATICALLY_MAPPED |
| `AppServerM23::DevQuantityTable` | L3 | STATICALLY_MAPPED |
| `AppServerM23::GradConstraint` | L3 | STATICALLY_MAPPED |
| `AppServerM23::GradModify` | L3 | STATICALLY_MAPPED |
| `AppServerM23::InputGrad` | L3 | STATICALLY_MAPPED |
| `AppServerM24::BenchPeriodDTM` | L3 | STATICALLY_MAPPED |
| `AppServerM24::BenchPeriodReport` | L3 | STATICALLY_MAPPED |
| `AppServerM24::BenchPeriodSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM24::CombineBench` | L3 | STATICALLY_MAPPED |
| `AppServerM24::CreateBenchObject` | L3 | STATICALLY_MAPPED |
| `AppServerM24::CreateExpandBench` | L3 | STATICALLY_MAPPED |
| `AppServerM24::CutBenchByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM24::EnterBenchNextPeriod` | L3 | STATICALLY_MAPPED |
| `AppServerM24::ExpandBenchSetup` | L3 | STATICALLY_MAPPED |
| `AppServerM24::ExpandBerm` | L3 | STATICALLY_MAPPED |
| `AppServerM24::InsertRoad` | L3 | STATICALLY_MAPPED |
| `AppServerM24::ReturnNPeriod` | L3 | STATICALLY_MAPPED |
| `AppServerM25::AddPolygonVertexPlane` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM25::Block2Flac3dGrid` | L3 | STATICALLY_MAPPED |
| `AppServerM25::ClearDefPlaneMark` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM25::CreateDefMixSectionSolid` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM25::CreateNonParallelSectionSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM25::DefinePolyLinePlane` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM25::DeleteTriangleByPlaneSelect` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM25::LoadDefPlane` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM25::OutputTetrahedronToFlac3d` | L3 | STATICALLY_MAPPED |
| `AppServerM25::SaveDefPlane` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM25::createMarchCubeAttributeSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM25::createMarchCubeSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM25::createSatObject` | L3 | STATICALLY_MAPPED |
| `AppServerM25::createSolidTet` | L3 | STATICALLY_MAPPED |
| `AppServerM25::quickLink` | L3 | STATICALLY_MAPPED |
| `AppServerM27::CloseSurveyDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM27::CreateAutomaticLaneway` | L3 | STATICALLY_MAPPED |
| `AppServerM27::CreateLeaderLine` | L3 | STATICALLY_MAPPED |
| `AppServerM27::DefineSurveryConstraint` | L3 | STATICALLY_MAPPED |
| `AppServerM27::DisplaySurveyDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM27::ExtractionPointData` | L3 | STATICALLY_MAPPED |
| `AppServerM27::ExtractionSourceData` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM27::MangeSurveyDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM27::MapToSurveyDatabaseFile` | L3 | STATICALLY_MAPPED |
| `AppServerM27::NewSurveyDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM27::OpenSurveyDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM27::PlotSurveyGraphic` | L3 | STATICALLY_MAPPED |
| `AppServerM2::AquireAverageHeight` | L3 | STATICALLY_MAPPED |
| `AppServerM2::AquirePatialPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM2::BlockModel2Flac3d` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CalcKnifeVolumn` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CalcKnifeVolumnByBaseLine` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CalcKnifeVolumnFace` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CalcVPCurve` | L3 | STATICALLY_MAPPED |
| `AppServerM2::ContourAdjustElevationByDrag` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CopyPointDescToExcel` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc1` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc2` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc3` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc4` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc5` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc6` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc7` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc8` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArc9` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateArcContinue` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateDgxBz` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateMidVertical` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateMultiSection` | L3 | STATICALLY_MAPPED |
| `AppServerM2::CreateNaturalSpline` | L3 | STATICALLY_MAPPED |
| `AppServerM2::Create_Circle_By_Tan_Tan_Radius` | L3 | STATICALLY_MAPPED |
| `AppServerM2::Create_Circle_By_Triangle` | L3 | STATICALLY_MAPPED |
| `AppServerM2::DeleteCheckPointByTol` | L3 | STATICALLY_MAPPED |
| `AppServerM2::DeleteNailAngle` | L3 | STATICALLY_MAPPED |
| `AppServerM2::DeletePolylinePoint` | L3 | STATICALLY_MAPPED |
| `AppServerM2::DigitalAlongPolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM2::GetGridVolumn` | L3 | STATICALLY_MAPPED |
| `AppServerM2::JointPolylineByAttr` | L3 | STATICALLY_MAPPED |
| `AppServerM2::NurbsSmoothPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM2::OutPutSegmentToExcel` | L3 | STATICALLY_MAPPED |
| `AppServerM2::PointAltitudeLabel` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM2::PolylineOffsetByPick` | L3 | STATICALLY_MAPPED |
| `AppServerM2::QuickUpdatePolyline` | L3 | STATICALLY_MAPPED |
| `AppServerM2::lb2xy` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::CoalSeamFaultModel` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::CombineTriangle` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::GetCentLineByTri` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::GetCenterLine` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::Input3ds` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::MidSmoothLine` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::MultiSectionPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::SetViewportByAngle` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::SetViewportByCamera` | L3 | STATICALLY_MAPPED |
| `AppServerM30_Sun::SmoothLine` | L3 | STATICALLY_MAPPED |
| `AppServerM33::BlockModelAttriInfoNew` | L3 | STATICALLY_MAPPED |
| `AppServerM33::BlockPartPercent` | L3 | STATICALLY_MAPPED |
| `AppServerM33::CalcTonnageGradeMapNew` | L3 | STATICALLY_MAPPED |
| `AppServerM33::ImportMicromineBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM33::ImportMicrominePoint` | L3 | STATICALLY_MAPPED |
| `AppServerM33::ImportScatter` | L3 | STATICALLY_MAPPED |
| `AppServerM33::ImportTotalStationData` | L3 | STATICALLY_MAPPED |
| `AppServerM33::SaveAsMicromineBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM34_Xie::Array` | L3 | STATICALLY_MAPPED |
| `AppServerM34_Xie::Create_Ellipse` | L3 | STATICALLY_MAPPED |
| `AppServerM34_Xie::Find` | L3 | STATICALLY_MAPPED |
| `AppServerM35::TemplateEdit` | L3 | STATICALLY_MAPPED |
| `AppServerM38::CreateBySolid` | L3 | STATICALLY_MAPPED |
| `AppServerM38::CreateByString` | L3 | STATICALLY_MAPPED |
| `AppServerM38::ExplodeOrCombine` | L3 | STATICALLY_MAPPED |
| `AppServerM38::InputMeshModel` | L3 | STATICALLY_MAPPED |
| `AppServerM38::Load3DMaxFile` | L3 | STATICALLY_MAPPED |
| `AppServerM38::ModifyImagePath` | L3 | STATICALLY_MAPPED |
| `AppServerM39::layerProperHelp` | L3 | STATICALLY_MAPPED |
| `AppServerM3::ClipDtmByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM3::CreateDtm` | L3 | STATICALLY_MAPPED |
| `AppServerM3::CreateDtmContour` | L3 | STATICALLY_MAPPED |
| `AppServerM3::CreatePointContour` | L3 | STATICALLY_MAPPED |
| `AppServerM3::CreateVoronioGraph` | L3 | STATICALLY_MAPPED |
| `AppServerM3::CutFillBalance` | L3 | STATICALLY_MAPPED |
| `AppServerM3::CutFillBySlice` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DTMCapacityAnalyse` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DTMSeperateByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DropPointOverDtm` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmAttributeEstimate` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmCalculate` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmConvertToSurfer` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmCreateByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmDrawVector` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmDtmReportVolume` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmDtmReserveDown` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmDtmReserveSolids` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmDtmReserveUp` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmRenderViewPort` | L3 | STATICALLY_MAPPED |
| `AppServerM3::DtmWidthContour` | L3 | STATICALLY_MAPPED |
| `AppServerM3::ExpandeStringToDtm` | L3 | STATICALLY_MAPPED |
| `AppServerM3::FaultAnimate` | L3 | STATICALLY_MAPPED |
| `AppServerM3::FaultAssignZValue` | L3 | STATICALLY_MAPPED |
| `AppServerM3::Get2DtmIntersectLine` | L3 | STATICALLY_MAPPED |
| `AppServerM3::GetShellOpenEdge` | L3 | STATICALLY_MAPPED |
| `AppServerM3::SurfaceMath` | L3 | STATICALLY_MAPPED |
| `AppServerM3::SurferGrid` | L3 | STATICALLY_MAPPED |
| `AppServerM3::TriLineIntersection` | L3 | STATICALLY_MAPPED |
| `AppServerM4::CombineShells` | L3 | STATICALLY_MAPPED |
| `AppServerM4::CreateAssistSlice` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM4::CreateMorphingString` | L3 | STATICALLY_MAPPED |
| `AppServerM4::DeleteSameSolids` | L3 | STATICALLY_MAPPED |
| `AppServerM4::InitialTriangle` | L3 | STATICALLY_MAPPED |
| `AppServerM4::LinkByManual` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SetAlgorithm0` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SetAlgorithm1` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SetAlgorithm2` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SetUseControlLine` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SetUseHeurestic` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SetUseRegion` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SetUseSeftIntersect` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SliceSplitSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM4::Solid3DDaunary` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidAlphaShap` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidAttriReport` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidBooleanDeference` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidBooleanInter` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidBooleanUnoin` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidContour` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidCreateOpenEdge` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidCreateSubLine` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDeleteByRectLine` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDeleteByRubberLine` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDeleteInsideString` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDeleteInvalidTri` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDeleteSelfIntersectTri` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDeleteSingleTriangle` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDeleteStichToPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDeleteStichToString` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDropStringOverSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDtmReserveDown` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidDtmReserveUp` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidExplodeShell` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidGrid` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidIntersectLine` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidLOD` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidMoveByString` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidOptimize` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidPolyhedronSubDivide` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidProjectBoundary` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidReserveInnerDtm` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidReserveOuterDtm` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidSplitFourpart` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidTopBotSurface` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidUpdate` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SolidsValidate` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SplitSolidByDTM` | L3 | STATICALLY_MAPPED |
| `AppServerM4::SplitSolidByPlane` | L3 | STATICALLY_MAPPED |
| `AppServerM4::TriangleBetweenSegment` | L3 | STATICALLY_MAPPED |
| `AppServerM4::TriangleClosedToOpen` | L3 | STATICALLY_MAPPED |
| `AppServerM4::TriangleInsideSegment` | L3 | STATICALLY_MAPPED |
| `AppServerM4::TriangleOpenToOpen` | L3 | STATICALLY_MAPPED |
| `AppServerM4::TriangleSingleTriangle` | L3 | STATICALLY_MAPPED |
| `AppServerM4::TriangleStringToPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CaclualteProjectWidth` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CaclualteProjectWidthMath` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CancelHideHoleBySelect` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CombineOreBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CombineOreZone` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CompositionByGeologyZoneNew` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CompsiteByHand` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CreateCompGradeTable` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CreateExtractDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CreateOreBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CreateOreBlockBySelect` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CreateOreBlockBySelectPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CreateOreBlockBySelectPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CreateOreBlockBySelectVoVo` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::CreateTriOreBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DBBasticsStatics` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DataBaseStyle` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DataBaseValidate` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DatabaseClosed` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DatabaseErase` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DatabaseOpen` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DatabaseUpdate` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DefineHoleConstraint` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DeleteHole` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DrawSliceCoordGrid` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::DrillHoleDisplay` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::EditDrillHole` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::ExplodeOreBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::ExtactDrillIntersectSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::ExtractDatabaseSample` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::ExtractDumyOreZonePoint` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::ExtractOreZonePoint` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::ExtractZoneFromDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::GradeCompsiteSetup` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::HideHoleByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::HideHoleBySelect` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::HolesSlicePlot` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::InputDrillHole` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::MGradeComposite` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::MGradeZone` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::MapDrillHoleDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::OreBlockLable` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::OreBlockReport` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::OreZoneToPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::SaveDatabaseGrapgh` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::SelectCalStyle` | L3 | STATICALLY_MAPPED |
| `AppServerM5Core::WriteZoneToDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::CalcSeamWasteRatio` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::CalculateDatabaseField` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::CreateAllSeamModel` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::CreateCoalSeamModel` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM5Ext::CreateSeamGridModel` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::DatabaseManage` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::DeleteDynCompositon` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::DisplayDynComposition` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::DynamicCompositonGeologyDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::DynamicCompositonGeologyDatabaseEdit` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::ExtractCoalSeamArray` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM5Ext::ExtractDrillHoleLog` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::ExtractDrillHolePosition` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::ExtractSeamAssayValue` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::ExtractSeamTopOrBotton` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::GetSeamWasteRockRatio` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::ImplicitSurface` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::ImportUpdateAllTableClipbrd` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::ImportUpdateAllTableData` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::ImportUpdateAllTableExcel` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::InsertDrillHoleLegend` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::NewDatabase` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::OutportAllTableData` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::OutportAllTableDataByCondition` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::RemoveUltraHighGradeEveryHole` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::SortCoalSeam` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM5Ext::StaticsDatabaseFieldZone` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::dynCompositionSetting` | L3 | STATICALLY_MAPPED |
| `AppServerM5Ext::reDisplayDynamicTrace` | L3 | STATICALLY_MAPPED |
| `AppServerM6::AssignBySolidID` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockContour` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockDisplayRedo` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockDisplayUndo` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelAquireBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelAsignSimpleValue` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelAssignPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelClose` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelColorInterp` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelCreateEllipsoid` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelDeletAttri` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelIndicatorKriging` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelInverseDist` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelMath` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelNearestDist` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelNew` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelNewAttri` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelOCtreeDisplay` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelOCtreeHide` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelOrdinaryKriging` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelReblock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelReport` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelReportCurrentCons` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelSaveConsBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelSimpleKriging` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelSummary` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockModelUniverseKriging` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockOctreeAddConstraint` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockOctreeReleaseAllConstraint` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockQueryOnPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BlockReportSortBySolid` | L1 | INTERACTIVE_ONLY |
| `AppServerM6::BlockReportSortString` | L3 | STATICALLY_MAPPED |
| `AppServerM6::BrowseBlockData` | L3 | STATICALLY_MAPPED |
| `AppServerM6::CancelBlockColorInterp` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ChangeAttriName` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ConvertTo2DGrid` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ConvertToFullblock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ExtractSufaceBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ExtractTopDownBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::HideDisplayBlockEdge` | L3 | STATICALLY_MAPPED |
| `AppServerM6::HideDisplayBlockFace` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ImportByTextCentroid` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ImportDatamineBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ImportIrregularBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ModifyBlockModel` | L3 | STATICALLY_MAPPED |
| `AppServerM6::NewRotateBlockModel` | L3 | STATICALLY_MAPPED |
| `AppServerM6::QuickBlockModel` | COMMENT_ONLY | STATICALLY_MAPPED |
| `AppServerM6::Read3DMimeBMFile` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ReadSurpacBlockModel` | L3 | STATICALLY_MAPPED |
| `AppServerM6::ReportByPolygonZValue` | L3 | STATICALLY_MAPPED |
| `AppServerM6::RunDowithData` | L3 | STATICALLY_MAPPED |
| `AppServerM6::RunKunmingReport` | L3 | STATICALLY_MAPPED |
| `AppServerM6::SaveAsBlockAsText` | L3 | STATICALLY_MAPPED |
| `AppServerM6::SaveAsSurpacBlock` | L3 | STATICALLY_MAPPED |
| `AppServerM6::SaveBlockTextFromatFile` | L3 | STATICALLY_MAPPED |
| `AppServerM6::SaveBlockToSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM6::SliceBlockByPolygon` | L3 | STATICALLY_MAPPED |
| `AppServerM6::SolidConstriant` | L3 | STATICALLY_MAPPED |
| `AppServerM6::StringConstraint` | L3 | STATICALLY_MAPPED |
| `AppServerM6::Write3DMineBMFileExt` | L3 | STATICALLY_MAPPED |
| `AppServerM6::WriteAs3DMineBMFileExt` | L3 | STATICALLY_MAPPED |
| `AppServerM6::createStripRadioLeval` | L3 | STATICALLY_MAPPED |
| `AppServerM7::CenterLineUgBranchSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM7::CreatePrefileSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM7::CreateProfileBySelect4Point` | L3 | STATICALLY_MAPPED |
| `AppServerM7::CreateSolidByWall` | L3 | STATICALLY_MAPPED |
| `AppServerM7::CreateSolidByWall2` | L3 | STATICALLY_MAPPED |
| `AppServerM7::CreateStatardProfile` | L3 | STATICALLY_MAPPED |
| `AppServerM7::CreateUgSection` | L3 | STATICALLY_MAPPED |
| `AppServerM7::CreateWallByCenterLine` | L3 | STATICALLY_MAPPED |
| `AppServerM7::DarwUgBranch` | L3 | STATICALLY_MAPPED |
| `AppServerM7::GetWallLineFromSolid` | L3 | STATICALLY_MAPPED |
| `AppServerM7::SurveyBy3HPointStepBatch` | L3 | STATICALLY_MAPPED |
| `AppServerM7::SurveyBy7HPointStepBatch` | L3 | STATICALLY_MAPPED |
| `AppServerM7::SurveyByStepBatch` | L3 | STATICALLY_MAPPED |
| `AppServerM7::SurveyByStepyaoLie` | L3 | STATICALLY_MAPPED |
| `AppServerM7::SurveyProfileByTwoPoint` | L3 | STATICALLY_MAPPED |
| `AppServerM7::UgSurveyAssignZ` | L3 | STATICALLY_MAPPED |
| `AppServerM7::UgSurveyLinkCross` | L3 | STATICALLY_MAPPED |
| `AppServerM7::UgSurveyLinkTwoProfile` | L3 | STATICALLY_MAPPED |
| `AppServerM8::BatchExtendPit` | L3 | STATICALLY_MAPPED |
| `AppServerM8::DefineRoadPara` | L3 | STATICALLY_MAPPED |
| `AppServerM8::DisplayStringToSurfaceDist` | L3 | STATICALLY_MAPPED |
| `AppServerM8::DrawPitRoadByHand` | L3 | STATICALLY_MAPPED |
| `AppServerM8::ExtendBenchSafeDist` | L3 | STATICALLY_MAPPED |
| `AppServerM8::ExtendFixedHeight` | L3 | STATICALLY_MAPPED |
| `AppServerM8::ExtendToSurface` | L3 | STATICALLY_MAPPED |
| `AppServerM8::InsertRoadCrossCrestToe` | L3 | STATICALLY_MAPPED |
| `AppServerM8::InsertRoadInCrestToe` | L3 | STATICALLY_MAPPED |
| `AppServerM8::InsertRoadOffsetToe` | L3 | STATICALLY_MAPPED |
| `AppServerM8::PitBlastOreShap` | L1 | STATICALLY_MAPPED |
| `AppServerM8::PitBlastVoronoiPlot` | L1 | STATICALLY_MAPPED |
| `AppServerM8::PitIBlastDatabaseGradeGrid` | L1 | STATICALLY_MAPPED |
| `AppServerM8::PitIBlastDatabaseImportData` | L1 | STATICALLY_MAPPED |
| `AppServerM8::PitIBlastDatabaseNew` | L1 | STATICALLY_MAPPED |
| `AppServerM8::PitIBlastDatabasePlotting` | L1 | STATICALLY_MAPPED |
| `AppServerM8::PitSchedCutByPolygonRoad` | L3 | STATICALLY_MAPPED |
| `AppServerM8::PitSchedCutByRoad` | L3 | STATICALLY_MAPPED |
| `AppServerM8::PitSchedCutByToe` | L3 | STATICALLY_MAPPED |
| `AppServerM8::PitSchedPrint` | L3 | STATICALLY_MAPPED |
| `AppServerM8::PitSchedReport` | L3 | STATICALLY_MAPPED |
| `AppServerM8::PitSchedSetup` | L3 | STATICALLY_MAPPED |
| `AppServerM8::SetupExtendPara` | L3 | STATICALLY_MAPPED |
| `AppServerM9::CreateVentBranch` | INTERACTIVE_OR_HUMAN | REQUIRES_HUMAN_OR_LICENSE |
| `AppServerM9::FanManage` | L3 | STATICALLY_MAPPED |
| `AppServerM9::ModifyFixQ` | L3 | STATICALLY_MAPPED |
| `AppServerM9::SelectMainFan` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentAnimation` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentBreakLine` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentChangeBranchDir` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentCheckValidate` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentContaminationPath` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentDisplay` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentEditAirWay` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentHide` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentReport` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentSetup` | L3 | STATICALLY_MAPPED |
| `AppServerM9::VentSimulate` | L1 | VERIFIED_LIVE |
| `AppServerMain::AcquireTransformCood` | L3 | STATICALLY_MAPPED |
| `AppServerMain::AppHelp` | L3 | STATICALLY_MAPPED |
| `AppServerMain::ButtonSphereOrbit` | L3 | STATICALLY_MAPPED |
| `AppServerMain::ButtonZOrbit` | L3 | STATICALLY_MAPPED |
| `AppServerMain::ConstantSpin` | L3 | STATICALLY_MAPPED |
| `AppServerMain::FileNew` | L3 | STATICALLY_MAPPED |
| `AppServerMain::FileOpen` | L3 | STATICALLY_MAPPED |
| `AppServerMain::OnFileRedo` | L3 | STATICALLY_MAPPED |
| `AppServerMain::OnFileUndo` | L3 | STATICALLY_MAPPED |
| `AppServerMain::QuickSaveFile` | L3 | STATICALLY_MAPPED |
| `AppServerMain::ReleaseProjectFile` | L3 | STATICALLY_MAPPED |
| `AppServerMain::SaveFile` | L3 | STATICALLY_MAPPED |
| `AppServerMain::SelectionCopyToClipbrd` | L3 | STATICALLY_MAPPED |
| `AppServerMain::ShowHideProperty` | INTERACTIVE_OR_HUMAN | REQUIRES_HUMAN_OR_LICENSE |
| `AppServerMain::SystemOption` | INTERACTIVE_OR_HUMAN | REQUIRES_HUMAN_OR_LICENSE |
| `AppServerMain::ViewFullScreen` | L3 | STATICALLY_MAPPED |
| `AppServerMicro::DK_FAN` | L3 | STATICALLY_MAPPED |
| `AppServerMicro::K_FAN` | L3 | STATICALLY_MAPPED |

## 别名

| 别名 | 目标命令 | 来源界面 | 状态 |
| --- | --- | --- | --- |
| `a` | `AppServerM1::Create_Arc` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `b` | `AppServerM1::Edit_BreakPartial` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `c` | `AppServerM1::Create_Circle` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `ch` | `AppServerM0::ShowHideProperty` | 00_标准界面、01_煤炭界面、02_地勘界面 | STATICALLY_MAPPED |
| `ch` | `AppServerMain::ShowHideProperty` | 03_通风界面 | STATICALLY_MAPPED |
| `cha` | `AppServerM1::Edit_Chamfer` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `co` | `AppServerM1::Edit_Copy` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `cp` | `AppServerM1::Edit_Copy` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `e` | `AppServerM1::SelectionDelete` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `ex` | `AppServerM1::Edit_Extend` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `f` | `AppServerM1::Edit_Fillet` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `h` | `AppServerM0::InsertHatch` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `l` | `AppServerM1::Create_line` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `la` | `AppServerM0::LayerManage` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `li` | `AppServerM0::ListObject` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `ls` | `AppServerM0::ListObject` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `lt` | `AppServerM0::LineTypeManage` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `m` | `AppServerM1::Edit_Move` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `ma` | `AppServerM0::MatchProperty` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `mo` | `AppServerM0::ShowHideProperty` | 00_标准界面、01_煤炭界面、02_地勘界面 | STATICALLY_MAPPED |
| `mo` | `AppServerMain::ShowHideProperty` | 03_通风界面 | STATICALLY_MAPPED |
| `mt` | `AppServerM0::InsertMText` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `o` | `AppServerM2::PolylineOffsetByPick` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `op` | `AppServerM0::SystemOption` | 00_标准界面、01_煤炭界面、02_地勘界面 | STATICALLY_MAPPED |
| `op` | `AppServerMain::SystemOption` | 03_通风界面 | STATICALLY_MAPPED |
| `p` | `AppServerM0::CameraPan` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `pl` | `AppServerM1::Create_Polyline` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `po` | `AppServerM1::Create_Point` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `pol` | `AppServerM1::Create_Polygon` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `rec` | `AppServerM1::Create_Rectangle` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `spl` | `AppServerM2::CreateNaturalSpline` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `st` | `AppServerM0::InsertSText` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `t` | `AppServerM0::InsertMText` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `tar` | `AppServerM0::CameraTarget` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `tr` | `AppServerM1::Edit_Trim` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `x` | `AppServerM1::EditExplode` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |
| `z` | `AppServerM0::CameraZoomBox` | 00_标准界面、01_煤炭界面、02_地勘界面、03_通风界面 | STATICALLY_MAPPED |

## Python 类

| 类 | 静态目录 | 状态 |
| --- | --- | --- |
| `BlockEstimate` | 仅运行时 | VERIFIED_LIVE |
| `BlocksReport` | 有 | VERIFIED_LIVE |
| `GeAnisotropy` | 有 | VERIFIED_LIVE |
| `GeAnn` | 有 | VERIFIED_LIVE |
| `GeBasicStatics` | 有 | VERIFIED_LIVE |
| `GeCamera` | 有 | VERIFIED_LIVE |
| `GeContour` | 有 | VERIFIED_LIVE |
| `GeCoordGrid` | 有 | VERIFIED_LIVE |
| `GeDesc` | 有 | VERIFIED_LIVE |
| `GeExcel` | 有 | VERIFIED_LIVE |
| `GeLine` | 有 | VERIFIED_LIVE |
| `GeLinkLine` | 有 | VERIFIED_LIVE |
| `GeLinkNearest` | 有 | VERIFIED_LIVE |
| `GeLinkTriangle` | 有 | VERIFIED_LIVE |
| `GeMSWord` | 有 | VERIFIED_LIVE |
| `GeMacroArgv` | 有 | VERIFIED_LIVE |
| `GeOffsetCurve` | 有 | VERIFIED_LIVE |
| `GePlane` | 有 | VERIFIED_LIVE |
| `GePolygonsBoolean` | 有 | VERIFIED_LIVE |
| `GeProfile2DBoundary` | 有 | VERIFIED_LIVE |
| `GeTableText` | 有 | VERIFIED_LIVE |
| `GeTriangle` | 有 | VERIFIED_LIVE |
| `IndicatorKriging` | 有 | VERIFIED_LIVE |
| `InverseDist` | 有 | VERIFIED_LIVE |
| `LayerEntityIter` | 有 | VERIFIED_LIVE |
| `LayerIter` | 有 | VERIFIED_LIVE |
| `LayerSubLayerEntityIter` | 有 | VERIFIED_LIVE |
| `ListBlocks` | 有 | VERIFIED_LIVE |
| `ListDb` | 有 | VERIFIED_LIVE |
| `ListDouble` | 有 | VERIFIED_LIVE |
| `ListInt` | 有 | VERIFIED_LIVE |
| `ListListPoint3d` | 有 | VERIFIED_LIVE |
| `ListListPoint4d` | 有 | VERIFIED_LIVE |
| `ListListString` | 有 | VERIFIED_LIVE |
| `ListPoint3d` | 有 | VERIFIED_LIVE |
| `ListPoint4d` | 有 | VERIFIED_LIVE |
| `ListString` | 有 | VERIFIED_LIVE |
| `Matrix3d` | 有 | VERIFIED_LIVE |
| `NearestDist` | 有 | VERIFIED_LIVE |
| `OrdinaryKriging` | 有 | VERIFIED_LIVE |
| `PlotObjectBuilder` | 有 | VERIFIED_LIVE |
| `Point3d` | 有 | VERIFIED_LIVE |
| `Point4d` | 有 | VERIFIED_LIVE |
| `PyBase` | 仅运行时 | VERIFIED_LIVE |
| `PyDbObject` | 有 | VERIFIED_LIVE |
| `SelectionIter` | 有 | VERIFIED_LIVE |
| `SimpleKriging` | 有 | VERIFIED_LIVE |
| `UniverseKriging` | 有 | VERIFIED_LIVE |
| `ViewportEntityIter` | 有 | VERIFIED_LIVE |
| `WinSelectionIter` | 有 | VERIFIED_LIVE |
| `pyAppSetting` | 有 | VERIFIED_LIVE |
| `pyBlockModel` | 有 | VERIFIED_LIVE |
| `pyBool` | 有 | VERIFIED_LIVE |
| `pyDatabase` | 有 | VERIFIED_LIVE |
| `pyDatabaseInfo` | 有 | VERIFIED_LIVE |
| `pyDb3DPolyline` | 有 | VERIFIED_LIVE |
| `pyDbArc` | 有 | VERIFIED_LIVE |
| `pyDbCircle` | 有 | VERIFIED_LIVE |
| `pyDbEllipse` | 有 | VERIFIED_LIVE |
| `pyDbFace` | 有 | VERIFIED_LIVE |
| `pyDbFontTable` | 有 | VERIFIED_LIVE |
| `pyDbHatch` | 有 | VERIFIED_LIVE |
| `pyDbHatchTable` | 有 | VERIFIED_LIVE |
| `pyDbLayer` | 有 | VERIFIED_LIVE |
| `pyDbLayerTable` | 有 | VERIFIED_LIVE |
| `pyDbLineTypeTableRecord` | 有 | VERIFIED_LIVE |
| `pyDbLinetypeTable` | 有 | VERIFIED_LIVE |
| `pyDbMText` | 有 | VERIFIED_LIVE |
| `pyDbOle2Frame` | 有 | VERIFIED_LIVE |
| `pyDbPicture` | 有 | VERIFIED_LIVE |
| `pyDbPoint` | 有 | VERIFIED_LIVE |
| `pyDbSText` | 有 | VERIFIED_LIVE |
| `pyDepthHoles` | 有 | VERIFIED_LIVE |
| `pyDouble` | 有 | VERIFIED_LIVE |
| `pyDrillHoleDatabase` | 有 | VERIFIED_LIVE |
| `pyDrillHoleManage` | 有 | VERIFIED_LIVE |
| `pyField` | 有 | VERIFIED_LIVE |
| `pyFileRead` | 有 | VERIFIED_LIVE |
| `pyFileReadCad` | 有 | VERIFIED_LIVE |
| `pyFileSave` | 有 | VERIFIED_LIVE |
| `pyFileSaveCad` | 有 | VERIFIED_LIVE |
| `pyFileSaveProject` | 有 | VERIFIED_LIVE |
| `pyFreeSamples` | 有 | VERIFIED_LIVE |
| `pyFromToRecord` | 有 | VERIFIED_LIVE |
| `pyHole` | 有 | VERIFIED_LIVE |
| `pyHoleConstraint` | 有 | VERIFIED_LIVE |
| `pyHoles` | 有 | VERIFIED_LIVE |
| `pyInt` | 有 | VERIFIED_LIVE |
| `pyLayerTree` | 有 | VERIFIED_LIVE |
| `pyPaperLayout` | 有 | VERIFIED_LIVE |
| `pyPaperLayoutManager` | 有 | VERIFIED_LIVE |
| `pyPlotMashineSettings` | 有 | VERIFIED_LIVE |
| `pyPlotViewport` | 有 | VERIFIED_LIVE |
| `pyString` | 有 | VERIFIED_LIVE |
| `pyTable` | 有 | VERIFIED_LIVE |
| `pyTables` | 有 | VERIFIED_LIVE |
| `pyViewChartLegend` | 有 | VERIFIED_LIVE |
| `pyVisualMineCommand` | 有 | VERIFIED_LIVE |

## Python 枚举

| 枚举 | 状态 |
| --- | --- |
| `App_Look` | VERIFIED_LIVE |
| `BlockDisplayFacePoint` | VERIFIED_LIVE |
| `BlockFillDir` | VERIFIED_LIVE |
| `BlockSubDivideType` | VERIFIED_LIVE |
| `Block_Attri_Type` | VERIFIED_LIVE |
| `Block_Boolean_Type` | VERIFIED_LIVE |
| `Block_ComBox_Type` | VERIFIED_LIVE |
| `Block_Const_Result` | VERIFIED_LIVE |
| `Block_Extend_Type` | VERIFIED_LIVE |
| `Block_Select_Sample_Type` | VERIFIED_LIVE |
| `BooleanType` | VERIFIED_LIVE |
| `CamaraOperateType` | VERIFIED_LIVE |
| `Cass_Block_Style` | VERIFIED_LIVE |
| `Constraint_Combine` | VERIFIED_LIVE |
| `CoordSystem` | VERIFIED_LIVE |
| `Cursor_Type` | VERIFIED_LIVE |
| `Degree_Output_Precision` | VERIFIED_LIVE |
| `Degree_Output_Type` | VERIFIED_LIVE |
| `DescShowContend` | VERIFIED_LIVE |
| `DescShowPosition` | VERIFIED_LIVE |
| `DirectionType` | VERIFIED_LIVE |
| `DisplayFaceStyle` | VERIFIED_LIVE |
| `EntityType` | VERIFIED_LIVE |
| `File_Version` | VERIFIED_LIVE |
| `Grad_Type` | VERIFIED_LIVE |
| `GraphicDevice` | VERIFIED_LIVE |
| `GridType` | VERIFIED_LIVE |
| `GrpahType` | VERIFIED_LIVE |
| `HoopsFacePattern` | VERIFIED_LIVE |
| `HoopsLinePattern` | VERIFIED_LIVE |
| `HoopsMarkerSymbol` | VERIFIED_LIVE |
| `Hoops_Coord_Trans` | VERIFIED_LIVE |
| `IterType` | VERIFIED_LIVE |
| `Language_Type` | VERIFIED_LIVE |
| `Layer_Click_Level` | VERIFIED_LIVE |
| `LeftDownGraphicType` | VERIFIED_LIVE |
| `Licnse_Version_Type` | VERIFIED_LIVE |
| `LinePlotWeight` | VERIFIED_LIVE |
| `Line_Intersection_type` | VERIFIED_LIVE |
| `LinkAlgorithm` | VERIFIED_LIVE |
| `Link_Triangle_Algorithm` | VERIFIED_LIVE |
| `MouseOrbit` | VERIFIED_LIVE |
| `ObjectType` | VERIFIED_LIVE |
| `OsnapMask` | VERIFIED_LIVE |
| `OsnapMode` | VERIFIED_LIVE |
| `PlotOrientation` | VERIFIED_LIVE |
| `Point_In_Polygon` | VERIFIED_LIVE |
| `PolygonBooleanOp` | VERIFIED_LIVE |
| `Polyon_Handness` | VERIFIED_LIVE |
| `Popup_Menu_Type` | VERIFIED_LIVE |
| `Resorce_Class` | VERIFIED_LIVE |
| `SaveFileType` | VERIFIED_LIVE |
| `SelectType` | VERIFIED_LIVE |
| `ShxFontType` | VERIFIED_LIVE |
| `Smooth_Polyline` | VERIFIED_LIVE |
| `TTF_Bezier_Type` | VERIFIED_LIVE |
| `ViewBackgroundColor` | VERIFIED_LIVE |
| `View_Space` | VERIFIED_LIVE |
| `swap_xyz` | VERIFIED_LIVE |
