yayo@yayo-IdeaPad-1-14IJL7:~/Escritorio/Organizar_Torneos_HUB$ cd movil
bash generar_apk.sh

==> Java 17
Falta el JDK 17: se instala con apt (pide tu clave).
[sudo] contraseña para yayo:          
Ign:1 http://packages.linuxmint.com zena InRelease                             
Obj:2 http://packages.linuxmint.com zena Release                               
Obj:4 http://repo.mysql.com/apt/ubuntu noble InRelease                         
Obj:5 https://packages.microsoft.com/repos/code stable InRelease               
Obj:6 https://brave-browser-apt-release.s3.brave.com stable InRelease          
Ign:7 https://downloads.claude.ai/claude-desktop/apt/stable stable InRelease   
Obj:8 http://archive.ubuntu.com/ubuntu noble InRelease                         
Obj:9 http://security.ubuntu.com/ubuntu noble-security InRelease               
Obj:10 https://downloads.claude.ai/claude-desktop/apt/stable stable Release    
Obj:11 http://archive.ubuntu.com/ubuntu noble-updates InRelease
Obj:13 http://archive.ubuntu.com/ubuntu noble-backports InRelease
Leyendo lista de paquetes... Hecho
Leyendo lista de paquetes... Hecho
Creando árbol de dependencias... Hecho
Leyendo la información de estado... Hecho
unzip ya está en su versión más reciente (6.0-28ubuntu4.1).
curl ya está en su versión más reciente (8.5.0-2ubuntu10.16).
El paquete indicado a continuación se instaló de forma automática y ya no es necesario.
  libmysqlclient24
Utilice «sudo apt autoremove» para eliminarlo.
Se instalarán los siguientes paquetes adicionales:
  ca-certificates-java java-common openjdk-17-jre-headless
Paquetes sugeridos:
  default-jre openjdk-17-demo openjdk-17-source fonts-ipafont-gothic
  fonts-ipafont-mincho fonts-wqy-microhei | fonts-wqy-zenhei fonts-indic
Se instalarán los siguientes paquetes NUEVOS:
  ca-certificates-java java-common openjdk-17-jdk-headless
  openjdk-17-jre-headless
0 actualizados, 4 nuevos se instalarán, 0 para eliminar y 49 no actualizados.
Se necesita descargar 120 MB de archivos.
Se utilizarán 273 MB de espacio de disco adicional después de esta operación.
Des:1 http://archive.ubuntu.com/ubuntu noble-updates/main amd64 ca-certificates-java all 20240118ubuntu0.24.04.2 [12,4 kB]
Des:2 http://archive.ubuntu.com/ubuntu noble/main amd64 java-common all 0.75+exp1 [6.798 B]
Des:3 http://archive.ubuntu.com/ubuntu noble-updates/main amd64 openjdk-17-jre-headless amd64 17.0.21.1+2-1~24.04.1 [48,2 MB]
Des:4 http://archive.ubuntu.com/ubuntu noble-updates/main amd64 openjdk-17-jdk-headless amd64 17.0.21.1+2-1~24.04.1 [71,7 MB]
Descargados 120 MB en 57s (2.094 kB/s)                                         
Seleccionando el paquete ca-certificates-java previamente no seleccionado.
(Leyendo la base de datos ... 584100 ficheros o directorios instalados actualmente.)
Preparando para desempaquetar .../ca-certificates-java_20240118ubuntu0.24.04.2_all.deb ...
Desempaquetando ca-certificates-java (20240118ubuntu0.24.04.2) ...
Seleccionando el paquete java-common previamente no seleccionado.
Preparando para desempaquetar .../java-common_0.75+exp1_all.deb ...
Desempaquetando java-common (0.75+exp1) ...
Seleccionando el paquete openjdk-17-jre-headless:amd64 previamente no seleccionado.
Preparando para desempaquetar .../openjdk-17-jre-headless_17.0.21.1+2-1~24.04.1_amd64.deb ...
Desempaquetando openjdk-17-jre-headless:amd64 (17.0.21.1+2-1~24.04.1) ...
Seleccionando el paquete openjdk-17-jdk-headless:amd64 previamente no seleccionado.
Preparando para desempaquetar .../openjdk-17-jdk-headless_17.0.21.1+2-1~24.04.1_amd64.deb ...
Desempaquetando openjdk-17-jdk-headless:amd64 (17.0.21.1+2-1~24.04.1) ...
Configurando java-common (0.75+exp1) ...
Configurando ca-certificates-java (20240118ubuntu0.24.04.2) ...
No JRE found. Skipping Java certificates setup.
Configurando openjdk-17-jre-headless:amd64 (17.0.21.1+2-1~24.04.1) ...
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/java para proveer /usr/bin/java (java) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jpackage para proveer /usr/bin/jpackage (jpackage) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/keytool para proveer /usr/bin/keytool (keytool) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/rmiregistry para proveer /usr/bin/rmiregistry (rmiregistry) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/lib/jexec para proveer /usr/bin/jexec (jexec) en modo automático
Procesando disparadores para man-db (2.12.0-4build2) ...
Procesando disparadores para ca-certificates-java (20240118ubuntu0.24.04.2) ...
Adding debian:ACCVRAIZ1.pem
Adding debian:AC_RAIZ_FNMT-RCM.pem
Adding debian:AC_RAIZ_FNMT-RCM_SERVIDORES_SEGUROS.pem
Adding debian:ANF_Secure_Server_Root_CA.pem
Adding debian:Actalis_Authentication_Root_CA.pem
Adding debian:Amazon_Root_CA_1.pem
Adding debian:Amazon_Root_CA_2.pem
Adding debian:Amazon_Root_CA_3.pem
Adding debian:Amazon_Root_CA_4.pem
Adding debian:Atos_TrustedRoot_Root_CA_ECC_TLS_2021.pem
Adding debian:Atos_TrustedRoot_Root_CA_RSA_TLS_2021.pem
Adding debian:Autoridad_de_Certificacion_Firmaprofesional_CIF_A62634068.pem
Adding debian:BJCA_Global_Root_CA1.pem
Adding debian:BJCA_Global_Root_CA2.pem
Adding debian:CA_Disig_Root_R2.pem
Adding debian:CFCA_EV_ROOT.pem
Adding debian:COMODO_ECC_Certification_Authority.pem
Adding debian:COMODO_RSA_Certification_Authority.pem
Adding debian:Certainly_Root_E1.pem
Adding debian:Certainly_Root_R1.pem
Adding debian:Certum_EC-384_CA.pem
Adding debian:Certum_Trusted_Network_CA.pem
Adding debian:Certum_Trusted_Network_CA_2.pem
Adding debian:Certum_Trusted_Root_CA.pem
Adding debian:D-TRUST_BR_Root_CA_1_2020.pem
Adding debian:D-TRUST_BR_Root_CA_2_2023.pem
Adding debian:D-TRUST_EV_Root_CA_1_2020.pem
Adding debian:D-TRUST_EV_Root_CA_2_2023.pem
Adding debian:D-TRUST_Root_Class_3_CA_2_2009.pem
Adding debian:D-TRUST_Root_Class_3_CA_2_EV_2009.pem
Adding debian:DigiCert_Assured_ID_Root_G2.pem
Adding debian:DigiCert_Assured_ID_Root_G3.pem
Adding debian:DigiCert_Global_Root_G2.pem
Adding debian:DigiCert_Global_Root_G3.pem
Adding debian:DigiCert_TLS_ECC_P384_Root_G5.pem
Adding debian:DigiCert_TLS_RSA4096_Root_G5.pem
Adding debian:DigiCert_Trusted_Root_G4.pem
Adding debian:GDCA_TrustAUTH_R5_ROOT.pem
Adding debian:GTS_Root_R1.pem
Adding debian:GTS_Root_R3.pem
Adding debian:GTS_Root_R4.pem
Adding debian:GlobalSign_ECC_Root_CA_-_R4.pem
Adding debian:GlobalSign_ECC_Root_CA_-_R5.pem
Adding debian:GlobalSign_Root_CA_-_R3.pem
Adding debian:GlobalSign_Root_CA_-_R6.pem
Adding debian:GlobalSign_Root_E46.pem
Adding debian:GlobalSign_Root_R46.pem
Adding debian:Go_Daddy_Root_Certificate_Authority_-_G2.pem
Adding debian:HARICA_TLS_ECC_Root_CA_2021.pem
Adding debian:HARICA_TLS_RSA_Root_CA_2021.pem
Adding debian:Hellenic_Academic_and_Research_Institutions_ECC_RootCA_2015.pem
Adding debian:Hellenic_Academic_and_Research_Institutions_RootCA_2015.pem
Adding debian:HiPKI_Root_CA_-_G1.pem
Adding debian:Hongkong_Post_Root_CA_3.pem
Adding debian:ISRG_Root_X1.pem
Adding debian:ISRG_Root_X2.pem
Adding debian:IdenTrust_Commercial_Root_CA_1.pem
Adding debian:IdenTrust_Public_Sector_Root_CA_1.pem
Adding debian:Izenpe.com.pem
Adding debian:Microsec_e-Szigno_Root_CA_2009.pem
Adding debian:Microsoft_ECC_Root_Certificate_Authority_2017.pem
Adding debian:Microsoft_RSA_Root_Certificate_Authority_2017.pem
Adding debian:NAVER_Global_Root_Certification_Authority.pem
Adding debian:NetLock_Arany_=Class_Gold=_Főtanúsítvány.pem
Adding debian:OISTE_Server_Root_ECC_G1.pem
Adding debian:OISTE_Server_Root_RSA_G1.pem
Adding debian:OISTE_WISeKey_Global_Root_GB_CA.pem
Adding debian:OISTE_WISeKey_Global_Root_GC_CA.pem
Adding debian:QuoVadis_Root_CA_2_G3.pem
Adding debian:SECOM_TLS_ECC_Root_CA_2024.pem
Adding debian:SECOM_TLS_RSA_Root_CA_2024.pem
Adding debian:SSL.com_EV_Root_Certification_Authority_ECC.pem
Adding debian:SSL.com_EV_Root_Certification_Authority_RSA_R2.pem
Adding debian:SSL.com_Root_Certification_Authority_ECC.pem
Adding debian:SSL.com_Root_Certification_Authority_RSA.pem
Adding debian:SSL.com_TLS_ECC_Root_CA_2022.pem
Adding debian:SSL.com_TLS_RSA_Root_CA_2022.pem
Adding debian:SZAFIR_ROOT_CA2.pem
Adding debian:Sectigo_Public_Server_Authentication_Root_E46.pem
Adding debian:Sectigo_Public_Server_Authentication_Root_R46.pem
Adding debian:SecureSign_Root_CA14.pem
Adding debian:SecureSign_Root_CA15.pem
Adding debian:Security_Communication_ECC_RootCA1.pem
Adding debian:Security_Communication_RootCA2.pem
Adding debian:Starfield_Root_Certificate_Authority_-_G2.pem
Adding debian:Starfield_Services_Root_Certificate_Authority_-_G2.pem
Adding debian:SwissSign_RSA_TLS_Root_CA_2022_-_1.pem
Adding debian:T-TeleSec_GlobalRoot_Class_2.pem
Adding debian:T-TeleSec_GlobalRoot_Class_3.pem
Adding debian:TUBITAK_Kamu_SM_SSL_Kok_Sertifikasi_-_Surum_1.pem
Adding debian:TWCA_CYBER_Root_CA.pem
Adding debian:TWCA_Global_Root_CA.pem
Adding debian:TWCA_Root_Certification_Authority.pem
Adding debian:Telekom_Security_TLS_ECC_Root_2020.pem
Adding debian:Telekom_Security_TLS_RSA_Root_2023.pem
Adding debian:Telia_EC_TLS_Root_CA_v3.pem
Adding debian:Telia_RSA_TLS_Root_CA_v3.pem
Adding debian:Telia_Root_CA_v2.pem
Adding debian:TrustAsia_Global_Root_CA_G3.pem
Adding debian:TrustAsia_Global_Root_CA_G4.pem
Adding debian:TrustAsia_TLS_ECC_Root_CA.pem
Adding debian:TrustAsia_TLS_RSA_Root_CA.pem
Adding debian:TunTrust_Root_CA.pem
Adding debian:UCA_Extended_Validation_Root.pem
Adding debian:UCA_Global_G2_Root.pem
Adding debian:USERTrust_ECC_Certification_Authority.pem
Adding debian:USERTrust_RSA_Certification_Authority.pem
Adding debian:certSIGN_Root_CA_G2.pem
Adding debian:e-Szigno_Root_CA_2017.pem
Adding debian:e-Szigno_TLS_Root_CA_2023.pem
Adding debian:vTrus_ECC_Root_CA.pem
Adding debian:vTrus_Root_CA.pem
done.
Configurando openjdk-17-jdk-headless:amd64 (17.0.21.1+2-1~24.04.1) ...
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jar para proveer /usr/bin/jar (jar) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jarsigner para proveer /usr/bin/jarsigner (jarsigner) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/javac para proveer /usr/bin/javac (javac) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/javadoc para proveer /usr/bin/javadoc (javadoc) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/javap para proveer /usr/bin/javap (javap) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jcmd para proveer /usr/bin/jcmd (jcmd) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jdb para proveer /usr/bin/jdb (jdb) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jdeprscan para proveer /usr/bin/jdeprscan (jdeprscan) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jdeps para proveer /usr/bin/jdeps (jdeps) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jfr para proveer /usr/bin/jfr (jfr) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jimage para proveer /usr/bin/jimage (jimage) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jinfo para proveer /usr/bin/jinfo (jinfo) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jlink para proveer /usr/bin/jlink (jlink) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jmap para proveer /usr/bin/jmap (jmap) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jmod para proveer /usr/bin/jmod (jmod) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jps para proveer /usr/bin/jps (jps) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jrunscript para proveer /usr/bin/jrunscript (jrunscript) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jshell para proveer /usr/bin/jshell (jshell) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jstack para proveer /usr/bin/jstack (jstack) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jstat para proveer /usr/bin/jstat (jstat) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jstatd para proveer /usr/bin/jstatd (jstatd) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/serialver para proveer /usr/bin/serialver (serialver) en modo automático
update-alternatives: utilizando /usr/lib/jvm/java-17-openjdk-amd64/bin/jhsdb para proveer /usr/bin/jhsdb (jhsdb) en modo automático
OK: /usr/lib/jvm/java-17-openjdk-amd64

==> SDK de Android
Descargando las herramientas de línea de comandos de Android (~150 MB)…
######################################################################### 100.0%
[=======================================] 100% Unzipping... platform-tools/sqlit

OK: /home/yayo/Android/Sdk

==> Dependencias de la app
OK

==> Proyecto Android
- Creating native directory (./android)
✔ Created native directory
- Updating package.json
✔ Updated package.json
- Running prebuild
✔ Finished prebuild

==> Compilando la APK (la primera vez tarda 10 a 20 minutos)
Downloading https://services.gradle.org/distributions/gradle-9.4.1-bin.zip
.............10%.............20%.............30%.............40%.............50%.............60%..............70%.............80%.............90%.............100%

Welcome to Gradle 9.4.1!

Here are the highlights of this release:
 - Java 26 support
 - Non-class-based JVM tests
 - Enhanced console progress bar

For more details see https://docs.gradle.org/9.4.1/release-notes.html

To honour the JVM settings for this build a single-use Daemon process will be forked. For more on this, please refer to https://docs.gradle.org/9.4.1/userguide/gradle_daemon.html#sec:disabling_the_daemon in the Gradle documentation.
Daemon will be stopped at the end of the build 

FAILURE: Build failed with an exception.

* Where:
Build file '/home/yayo/Escritorio/Organizar_Torneos_HUB/movil/node_modules/expo-modules-autolinking/android/expo-gradle-plugin/expo-autolinking-plugin-shared/build.gradle.kts' line: 5

* What went wrong:
Plugin [id: 'org.jetbrains.kotlin.plugin.serialization', version: '1.9.24'] was not found in any of the following sources:

- Gradle Core Plugins (plugin is not in 'org.gradle' namespace)
- Included Builds (No included builds contain this plugin)
- Plugin Repositories (could not resolve plugin artifact 'org.jetbrains.kotlin.plugin.serialization:org.jetbrains.kotlin.plugin.serialization.gradle.plugin:1.9.24')
  Searched in the following repositories:
    MavenRepo
    Google
    Gradle Central Plugin Repository

* Try:
> Run with --stacktrace option to get the stack trace.
> Run with --info or --debug option to get more log output.
> Run with --scan to get full insights from a Build Scan (powered by Develocity).
> Get more help at https://help.gradle.org.

BUILD FAILED in 9m 45s
yayo@yayo-IdeaPad-1-14IJL7:~/Escritorio/Organizar_Torneos_HUB/movil$ 


